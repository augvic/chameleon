#include <qpa/qplatformthemeplugin.h>

#include "platform_theme.h"

/** The plugin Qt loads for QT_QPA_PLATFORMTHEME=thememygnome. */
class PlatformThemePlugin : public QPlatformThemePlugin {
    Q_OBJECT
    Q_PLUGIN_METADATA(IID QPlatformThemeFactoryInterface_iid FILE "platform_theme.json")

public:
    QPlatformTheme *create(const QString &key, const QStringList &) override
    {
        return key.compare(QLatin1String("thememygnome"), Qt::CaseInsensitive) == 0 ? new PlatformTheme : nullptr;
    }
};

#include "plugin.moc"
