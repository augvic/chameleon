#include <QtWaylandClient/private/qwaylanddecorationplugin_p.h>

#include "decoration.h"

/** The plugin Qt loads for QT_WAYLAND_DECORATION=thememygnome. */
class DecorationPlugin : public QtWaylandClient::QWaylandDecorationPlugin {
    Q_OBJECT
    Q_PLUGIN_METADATA(IID QWaylandDecorationFactoryInterface_iid FILE "decoration.json")

public:
    QtWaylandClient::QWaylandAbstractDecoration *create(const QString &key, const QStringList &) override
    {
        return key.compare(QLatin1String("thememygnome"), Qt::CaseInsensitive) == 0 ? new Decoration : nullptr;
    }
};

#include "plugin.moc"
