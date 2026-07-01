from __future__ import annotations

import ast
import hashlib
from dataclasses import dataclass
from typing import Iterable

from src.core.models import ApiTarget
from src.tools.ast_parser import ParsedPythonFile

HTTP_METHODS = {"get", "post", "put", "delete", "patch", "options", "head"}
FASTAPI_RECEIVERS = {"app", "router", "api", "fastapi_router"}
FLASK_ROUTE_ATTRS = {"route"}
DRF_BASE_NAMES = {"APIView", "ViewSet", "GenericViewSet", "ModelViewSet", "ReadOnlyModelViewSet", "View"}


@dataclass(frozen=True)
class RouteInfo:
    framework: str
    http_method: str | None
    path: str | None


class ApiRouteDetectorTool:
    def decorator_text(self, decorator: ast.AST) -> str:
        try:
            return ast.unparse(decorator)
        except Exception:
            return "<decorator>"

    def find_route(self, decorators: list[ast.expr]) -> RouteInfo | None:
        for decorator in decorators:
            info = self._route_from_decorator(decorator)
            if info:
                return info
        return None

    def _route_from_decorator(self, decorator: ast.AST) -> RouteInfo | None:
        call = decorator if isinstance(decorator, ast.Call) else None
        if not call or not isinstance(call.func, ast.Attribute):
            return None
        attr = call.func.attr.lower()
        receiver = self._receiver_name(call.func.value)
        path = self._first_string_arg(call)
        if attr in HTTP_METHODS and receiver in FASTAPI_RECEIVERS:
            return RouteInfo("fastapi", attr.upper(), path)
        if attr in FLASK_ROUTE_ATTRS:
            methods = self._methods_keyword(call)
            return RouteInfo("flask", "|".join(methods) if methods else "GET", path)
        return None

    def is_drf_class(self, node: ast.ClassDef) -> bool:
        return any(self._base_name(base) in DRF_BASE_NAMES for base in node.bases)

    def _receiver_name(self, node: ast.AST) -> str:
        if isinstance(node, ast.Name):
            return node.id.lower()
        if isinstance(node, ast.Attribute):
            return node.attr.lower()
        return ""

    def _base_name(self, node: ast.AST) -> str:
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            return node.attr
        if isinstance(node, ast.Subscript):
            return self._base_name(node.value)
        return ""

    def _first_string_arg(self, call: ast.Call) -> str | None:
        if call.args and isinstance(call.args[0], ast.Constant) and isinstance(call.args[0].value, str):
            return call.args[0].value
        for keyword in call.keywords:
            if keyword.arg in {"path", "rule"} and isinstance(keyword.value, ast.Constant) and isinstance(
                    keyword.value.value, str):
                return keyword.value.value
        return None

    def _methods_keyword(self, call: ast.Call) -> list[str]:
        for keyword in call.keywords:
            if keyword.arg == "methods" and isinstance(keyword.value, (ast.List, ast.Tuple, ast.Set)):
                return [elt.value.upper() for elt in keyword.value.elts if
                        isinstance(elt, ast.Constant) and isinstance(elt.value, str)]
        return []


class ApiDiscoveryEngine:
    def __init__(self, route_detector: ApiRouteDetectorTool | None = None) -> None:
        self.route_detector = route_detector or ApiRouteDetectorTool()

    def discover(self, parsed_files: Iterable[ParsedPythonFile]) -> list[ApiTarget]:
        targets: list[ApiTarget] = []
        seen: set[str] = set()
        for parsed in parsed_files:
            targets.extend(self._discover_file(parsed, seen))
        return targets

    def _discover_file(self, parsed: ParsedPythonFile, seen: set[str]) -> list[ApiTarget]:
        targets: list[ApiTarget] = []
        for node in parsed.tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and self._is_public(node.name):
                route = self.route_detector.find_route(node.decorator_list)
                targets.append(self._target(parsed, node, "endpoint" if route else "function", route, node.name, seen))
            elif isinstance(node, ast.ClassDef) and self._is_public(node.name):
                class_route = RouteInfo("drf", None, None) if self.route_detector.is_drf_class(node) else None
                targets.append(self._target(parsed, node, "class", class_route, node.name, seen))
                for child in node.body:
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and self._is_public(child.name):
                        route = self.route_detector.find_route(child.decorator_list)
                        if route is None and class_route:
                            route = class_route
                        targets.append(
                            self._target(parsed, child, "endpoint" if route and route.path else "method", route,
                                         f"{node.name}.{child.name}", seen))
        return targets

    def _target(self, parsed: ParsedPythonFile, node: ast.AST, kind: str, route: RouteInfo | None, qualname: str,
                seen: set[str]) -> ApiTarget:
        line_start = getattr(node, "lineno", 1)
        line_end = getattr(node, "end_lineno", line_start)
        raw_id = f"{parsed.relative_path}:{qualname}:{line_start}:{kind}"
        api_id = hashlib.sha1(raw_id.encode()).hexdigest()[:16]
        if api_id in seen:
            api_id = hashlib.sha1((raw_id + ":dup").encode()).hexdigest()[:16]
        seen.add(api_id)
        if kind == "endpoint" and route:
            display = f"{route.http_method or 'HTTP'} {route.path or '<unknown-path>'}"
        else:
            display = f"{kind}: {qualname}"
        decorators = [self.route_detector.decorator_text(d) for d in getattr(node, "decorator_list", [])]
        return ApiTarget(
            id=api_id,
            kind=kind,  # type: ignore[arg-type]
            framework=route.framework if route else None,
            http_method=route.http_method if route else None,
            path=route.path if route else None,
            module=parsed.module,
            qualname=qualname,
            file_path=parsed.relative_path,
            line_start=line_start,
            line_end=line_end,
            signature=self._signature(node, qualname),
            docstring=ast.get_docstring(node) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                                                                   ast.ClassDef)) else None,
            display_name=display,
            decorators=decorators,
        )

    def _signature(self, node: ast.AST, qualname: str) -> str:
        if isinstance(node, ast.ClassDef):
            return f"class {qualname}"
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            try:
                return f"{qualname}({ast.unparse(node.args)})"
            except Exception:
                return f"{qualname}(...)"
        return qualname

    def _is_public(self, name: str) -> bool:
        return not name.startswith("_")
