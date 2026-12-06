SAMPLE_ICONS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Folder", ("folder", "inode-directory")),
    ("Documents", ("folder-documents",)),
    ("Downloads", ("folder-download", "folder-downloads")),
    ("Home", ("user-home", "folder-home")),
    ("Trash", ("user-trash", "trash-empty")),
    ("Terminal", ("utilities-terminal", "org.gnome.Terminal", "terminal")),
    ("Settings", ("preferences-system", "org.gnome.Settings", "systemsettings")),
    ("Browser", ("web-browser", "firefox", "internet-web-browser")),
    ("Text editor", ("accessories-text-editor", "org.gnome.TextEditor", "text-editor")),
    ("Image", ("image-x-generic",)),
    ("Audio", ("audio-x-generic",)),
    ("Archive", ("package-x-generic", "application-x-archive")),
    ("Search", ("system-search", "edit-find")),
    ("Calculator", ("accessories-calculator", "org.gnome.Calculator")),
    ("Mail", ("internet-mail", "mail-client")),
    ("Software", ("system-software-install", "org.gnome.Software")),
)
RECOLORABLE_PREFIXES: tuple[str, ...] = ("folder", "user-home", "inode-directory")
