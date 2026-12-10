#include <QStylePlugin>

#include "flat_style.h"

/** The plugin Qt loads for the ThemeMyGnome style, which the platform theme asks for. */
class FlatStylePlugin : public QStylePlugin {
    Q_OBJECT
    Q_PLUGIN_METADATA(IID QStyleFactoryInterface_iid FILE "flat_style.json")

public:
    QStyle *create(const QString &key) override
    {
        return key.compare(QLatin1String("ThemeMyGnome"), Qt::CaseInsensitive) == 0 ? new FlatStyle : nullptr;
    }
};

#include "plugin.moc"
