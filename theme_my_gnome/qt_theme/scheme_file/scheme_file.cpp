#include "scheme_file.h"

#include <QCoreApplication>
#include <QFileInfo>
#include <QSettings>
#include <QStandardPaths>

namespace {

/** The roles qt5ct and qt6ct list too, in QPalette::ColorRole's order. */
constexpr int ROLE_COUNT = 21;

QStringList colorList(const QVariant &value)
{
    // QSettings splits a comma separated value into a list; a single color stays a string.
    return value.userType() == QMetaType::QStringList ? value.toStringList() : value.toString().split(QLatin1Char(','));
}

bool readGroup(const QSettings &settings, const char *key, QPalette::ColorGroup group, QPalette &palette)
{
    const QStringList colors = colorList(settings.value(QLatin1String(key)));
    if (colors.size() < ROLE_COUNT)
        return false;
    for (int role = 0; role < ROLE_COUNT; ++role) {
        const QColor color(colors.at(role).trimmed());
        if (!color.isValid())
            return false;
        palette.setColor(group, static_cast<QPalette::ColorRole>(role), color);
    }
    return true;
}

} // namespace

bool QtScheme::isOpaqueApp() const
{
    // The program's file name too: an app may name itself only after Qt has started.
    const QStringList names = {QCoreApplication::applicationName().toLower(),
                               QFileInfo(QCoreApplication::applicationFilePath()).fileName().toLower()};
    for (const QString &app : opaqueApps) {
        if (names.contains(app.toLower()))
            return true;
    }
    return false;
}

QString SchemeFile::path()
{
    const QString overridden = qEnvironmentVariable("THEME_MY_GNOME_QT_CONFIG");
    if (!overridden.isEmpty())
        return overridden;
    return QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation) + QLatin1String("/theme-my-gnome/qt.conf");
}

QtScheme SchemeFile::read(const QString &path)
{
    QtScheme scheme;
    if (!QFileInfo::exists(path))
        return scheme;
    QSettings settings(path, QSettings::IniFormat);
    settings.beginGroup(QStringLiteral("Palette"));
    const bool complete = readGroup(settings, "active", QPalette::Active, scheme.palette)
        && readGroup(settings, "inactive", QPalette::Inactive, scheme.palette)
        && readGroup(settings, "disabled", QPalette::Disabled, scheme.palette);
    settings.endGroup();
    if (!complete)
        return scheme;

    settings.beginGroup(QStringLiteral("Look"));
    scheme.dark = settings.value(QStringLiteral("dark"), false).toBool();
    scheme.accent = QColor(settings.value(QStringLiteral("accent")).toString());
    if (!scheme.accent.isValid())
        scheme.accent = scheme.palette.color(QPalette::Active, QPalette::Highlight);
    scheme.opacity = qBound(0, settings.value(QStringLiteral("opacity"), 100).toInt(), 100);
    scheme.radius = qBound(0, settings.value(QStringLiteral("radius"), 6).toInt(), 24);
    settings.endGroup();
#if QT_VERSION >= QT_VERSION_CHECK(6, 6, 0)
    for (const auto group : {QPalette::Active, QPalette::Inactive, QPalette::Disabled})
        scheme.palette.setColor(group, QPalette::Accent, scheme.accent);
#endif

    settings.beginGroup(QStringLiteral("Fonts"));
    scheme.generalFont = settings.value(QStringLiteral("general")).toString();
    scheme.fixedFont = settings.value(QStringLiteral("fixed")).toString();
    settings.endGroup();

    scheme.iconTheme = settings.value(QStringLiteral("Icons/theme")).toString();
    for (const QString &app : colorList(settings.value(QStringLiteral("Windows/opaque_apps")))) {
        if (!app.trimmed().isEmpty())
            scheme.opaqueApps.append(app.trimmed());
    }
    // Commas split QSettings values: the layout is put back together.
    const QVariant buttons = settings.value(QStringLiteral("Decoration/buttons"));
    if (buttons.isValid())
        scheme.buttonLayout = colorList(buttons).join(QLatin1Char(','));
    scheme.windowRadius = qBound(0, settings.value(QStringLiteral("Decoration/window_radius"), 12).toInt(), 60);
    scheme.valid = true;
    return scheme;
}
