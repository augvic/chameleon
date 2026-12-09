STYLE_SHEET = """
QLabel#pageTitle { font-size: 20pt; font-weight: 600; }
QLabel#pageCaption, QLabel#sectionCaption { color: palette(placeholder-text); }
QLabel#sectionTitle { font-size: 12pt; font-weight: 600; }
QFrame#formSection { background: palette(base); border: 1px solid palette(midlight); border-radius: 12px; }
QFrame#sidebar { border-right: 1px solid palette(midlight); }
QListWidget#navigation { border: none; background: transparent; font-size: 11pt; outline: none; }
QListWidget#navigation::item { padding: 8px 12px; margin: 2px 0; border-radius: 8px; }
QListWidget#navigation::item:hover:!selected { background: rgba(127, 127, 127, 0.15); }
QComboBox { combobox-popup: 0; }
QComboBox QAbstractItemView { padding: 4px; outline: none; }
QComboBox QAbstractItemView::item { padding: 4px 8px; min-height: 22px; border-radius: 4px; }
QComboBox QAbstractItemView::item:selected, QComboBox QAbstractItemView::item:hover { background: palette(highlight); color: palette(highlighted-text); }
QListWidget#navigation::item:selected { background: palette(highlight); color: palette(highlighted-text); }
QFrame#actionBar { border-top: 1px solid palette(midlight); }
QLabel#notice { background: rgba(229, 165, 10, 0.18); border: 1px solid rgba(229, 165, 10, 0.6); border-radius: 8px; padding: 8px 10px; }
QLabel#wallpaperPreview { background: palette(mid); border-radius: 8px; }
QPushButton#applyButton { padding: 6px 22px; font-weight: 600; }
"""
