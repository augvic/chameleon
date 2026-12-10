#pragma once

#include <QColor>
#include <QPalette>
#include <QString>
#include <QStringList>

/**
 * Set by the platform theme on the windows it makes translucent, before Qt makes them: the style lets the desktop
 * through those only, and leaves alone the windows an app makes translucent itself.
 */
constexpr char TRANSLUCENT_PROPERTY[] = "_theme_my_gnome_translucent";

/** What Theme My GNOME tells Qt apps: the color scheme's palette and look, the fonts and the icon theme. */
struct QtScheme {
    bool valid = false;
    QPalette palette;
    bool dark = false;
    QColor accent;
    /** How opaque app windows are, from 0 to 100: below 100 they are translucent, and GNOME Shell blurs behind. */
    int opacity = 100;
    /** The corner radius of buttons, fields and menus, in pixels. */
    int radius = 6;
    /**
     * The fonts as QFont::toString writes them. Kept as text: a QFont made while Qt is still starting fixes the
     * application's font before the platform theme is asked for it.
     */
    QString generalFont;
    QString fixedFont;
    QString iconTheme;
    /** Apps that draw video or OpenGL, which would show through a translucent window: they stay opaque. */
    QStringList opaqueApps;
    /** The title bar's buttons, as GNOME's button-layout lists them: "appmenu:minimize,maximize,close". */
    QString buttonLayout = QStringLiteral(":close");
    /** The top corners of Theme My GNOME's Wayland title bar, in pixels. */
    int windowRadius = 12;

    /** Whether this app is one of opaqueApps. */
    bool isOpaqueApp() const;
};

/**
 * Reads ~/.config/theme-my-gnome/qt.conf, which Theme My GNOME writes whenever it applies a look. Both the platform
 * theme and the style read it, each in its own plugin.
 *
 *   [Palette]  active, inactive, disabled: the 21 colors of each group, in QPalette::ColorRole's order
 *   [Look]     dark, accent, opacity, radius
 *   [Fonts]    general, fixed: as QFont::toString writes them
 *   [Icons]    theme
 *   [Windows]  opaque_apps: app names that stay opaque
 *   [Decoration] buttons: GNOME's button-layout
 */
class SchemeFile {
public:
    /** The file, or THEME_MY_GNOME_QT_CONFIG when it is set. */
    static QString path();
    static QtScheme read(const QString &path);
};
