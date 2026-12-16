from dataclasses import dataclass

from app.modules.user.account.exceptions import InvalidKeyboardShortcuts

_MODIFIERS = {"mod", "ctrl", "meta", "alt", "shift"}


def _binding(keys: list[str]) -> tuple[str, ...]:
    if not isinstance(keys, list) or not 1 <= len(keys) <= 5:
        raise InvalidKeyboardShortcuts("A shortcut requires one to five keys.")
    if any(
        not isinstance(key, str)
        or not 1 <= len(key) <= 32
        or key != key.lower()
        or not key.isprintable()
        or key.isspace()
        for key in keys
    ):
        raise InvalidKeyboardShortcuts("Invalid shortcut keys.")
    primary = [key for key in keys if key not in _MODIFIERS]
    if (
        len(primary) != 1
        or primary[0] in {"dead", "unidentified", "control"}
        or len(set(keys)) != len(keys)
    ):
        raise InvalidKeyboardShortcuts("Invalid shortcut keys.")
    return tuple(keys)


@dataclass(frozen=True, slots=True, init=False)
class KeyboardShortcuts:
    bindings: tuple[tuple[str, tuple[str, ...]], ...]

    def __init__(self, values: dict[str, list[str] | None]):
        required = {"toggleSidebar", "openSettings"}
        if (
            not isinstance(values, dict)
            or not required <= values.keys()
            or values.keys() - required - {"openProfile"}
        ):
            raise InvalidKeyboardShortcuts("Invalid shortcut fields.")
        bindings = [(name, _binding(values[name])) for name in ("toggleSidebar", "openSettings")]
        if values.get("openProfile") is not None:
            bindings.append(("openProfile", _binding(values["openProfile"])))
        for modifier in ("meta", "ctrl"):
            seen = set()
            for _, keys in bindings:
                resolved = frozenset(modifier if key == "mod" else key for key in keys)
                if len(resolved) != len(keys):
                    raise InvalidKeyboardShortcuts("Duplicate shortcut modifier.")
                if resolved in seen:
                    raise InvalidKeyboardShortcuts(
                        "Shortcut bindings must be distinct on every platform."
                    )
                seen.add(resolved)
        object.__setattr__(self, "bindings", tuple(bindings))

    def as_dict(self) -> dict[str, list[str]]:
        return {name: list(keys) for name, keys in self.bindings}
