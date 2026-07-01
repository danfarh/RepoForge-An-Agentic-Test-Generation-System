from __future__ import annotations

from src.core.models import ApiTarget, GenerationMode


class ChatRouterAgent:
    role = "Interpret natural-language test requests and convert them into safe retrieval queries."

    def route(
        self,
        chat_request: str,
        selected_api_ids: list[str],
        generation_mode: GenerationMode,
        targets: list[ApiTarget],
    ) -> tuple[GenerationMode, str, list[str]]:
        """Build a retrieval query without changing the UI-selected generation mode.

        The radio button in the Shiny UI is the source of truth for whether the
        user wants unit tests or user-scenario tests. The chat text is used only
        to identify endpoints/functions/classes and test cases. This prevents a
        request like "scenario for wrong password" from accidentally switching
        a UI-selected Unit test generation into scenario mode, or the reverse.
        """
        request = chat_request.strip()
        lowered = request.lower()

        # Do not override this from chat text.
        mode: GenerationMode = generation_mode

        selected = list(dict.fromkeys(selected_api_ids))

        if request and not selected:
            tokens = [
                token
                for token in lowered.replace("/", " ").replace(".", " ").replace("_", " ").split()
                if len(token) > 1
            ]
            for target in targets:
                haystack = " ".join(
                    part
                    for part in [
                        target.display_name,
                        target.qualname,
                        target.path or "",
                        target.http_method or "",
                        target.framework or "",
                        target.kind,
                    ]
                    if part
                ).lower()

                if target.qualname.lower() in lowered:
                    selected.append(target.id)
                elif target.path and target.path.lower() in lowered:
                    selected.append(target.id)
                elif target.display_name.lower() in lowered:
                    selected.append(target.id)
                elif any(token in haystack for token in tokens):
                    selected.append(target.id)

            selected = list(dict.fromkeys(selected))[:5]

        query_parts = [mode, request]
        selected_set = set(selected)
        for target in targets:
            if target.id in selected_set:
                query_parts.extend(
                    [
                        target.display_name,
                        target.qualname,
                        target.path or "",
                        target.http_method or "",
                        target.framework or "",
                    ]
                )

        query = " ".join(str(part) for part in query_parts if part).strip()
        return mode, query, selected
