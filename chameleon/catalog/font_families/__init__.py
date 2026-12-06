class FontFamilies:
    def available(self) -> list[str]:
        try:
            from PySide6.QtGui import QFontDatabase
        except ImportError:
            return []
        return sorted(set(QFontDatabase.families()), key=str.lower)

    def monospace(self) -> list[str]:
        try:
            from PySide6.QtGui import QFontDatabase
        except ImportError:
            return []
        return sorted({family for family in QFontDatabase.families() if QFontDatabase.isFixedPitch(family)}, key=str.lower)
