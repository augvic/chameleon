#include "symbolic_icon_engine.h"

#include <QGuiApplication>
#include <QImage>
#include <QPainter>
#include <QPalette>
#include <QPixmapCache>
#include <QtGui/private/qiconloader_p.h>

namespace {

/** Below this saturation a color is the icon's gray, repainted; above it, a colored detail, kept. */
constexpr qreal GRAY = 0.25;
thread_local int looking = 0;

QColor inkFor(QIcon::Mode mode)
{
    const QPalette palette = QGuiApplication::palette();
    switch (mode) {
    case QIcon::Disabled:
        return palette.color(QPalette::Disabled, QPalette::WindowText);
    case QIcon::Selected:
        return palette.color(QPalette::Active, QPalette::HighlightedText);
    default:
        return palette.color(QPalette::Active, QPalette::WindowText);
    }
}

QPixmap repaint(const QPixmap &source, const QColor &ink)
{
    QImage image = source.toImage().convertToFormat(QImage::Format_ARGB32);
    for (int y = 0; y < image.height(); ++y) {
        auto *line = reinterpret_cast<QRgb *>(image.scanLine(y));
        for (int x = 0; x < image.width(); ++x) {
            const QRgb pixel = line[x];
            if (qAlpha(pixel) == 0 || QColor::fromRgb(pixel).hslSaturationF() >= GRAY)
                continue;
            line[x] = qRgba(ink.red(), ink.green(), ink.blue(), qAlpha(pixel));
        }
    }
    QPixmap result = QPixmap::fromImage(image);
    result.setDevicePixelRatio(source.devicePixelRatio());
    return result;
}

} // namespace

SymbolicIconEngine::SymbolicIconEngine(const QString &iconName)
    : m_iconName(iconName)
{
}

bool SymbolicIconEngine::isLooking()
{
    return looking > 0;
}

QIcon SymbolicIconEngine::base() const
{
    if (m_base.isNull()) {
        // Qt's own engine for the name: the platform theme steps aside while it is made.
        ++looking;
        m_base = QIcon(QIconLoader::instance()->iconEngine(m_iconName));
        --looking;
    }
    return m_base;
}

QPixmap SymbolicIconEngine::scaledPixmap(const QSize &size, QIcon::Mode mode, QIcon::State state, qreal scale)
{
    const QColor ink = inkFor(mode);
    const QString key = QStringLiteral("theme-my-gnome-symbolic:%1:%2x%3@%4:%5:%6:%7").arg(m_iconName).arg(size.width()).arg(size.height())
                            .arg(scale).arg(int(mode)).arg(int(state)).arg(ink.rgba());
    QPixmap cached;
    if (QPixmapCache::find(key, &cached))
        return cached;
    // Disabled icons are faded by the ink itself, not by Qt's own effect on top of it.
    const QPixmap source = base().pixmap(size, scale, mode == QIcon::Disabled ? QIcon::Normal : mode, state);
    const QPixmap result = source.isNull() ? source : repaint(source, ink);
    QPixmapCache::insert(key, result);
    return result;
}

QPixmap SymbolicIconEngine::pixmap(const QSize &size, QIcon::Mode mode, QIcon::State state)
{
    return scaledPixmap(size, mode, state, 1.0);
}

void SymbolicIconEngine::paint(QPainter *painter, const QRect &rect, QIcon::Mode mode, QIcon::State state)
{
    const qreal scale = painter->device() != nullptr ? painter->device()->devicePixelRatioF() : 1.0;
    painter->drawPixmap(rect, scaledPixmap(rect.size(), mode, state, scale));
}

QSize SymbolicIconEngine::actualSize(const QSize &size, QIcon::Mode mode, QIcon::State state)
{
    return base().actualSize(size, mode, state);
}

QList<QSize> SymbolicIconEngine::availableSizes(QIcon::Mode mode, QIcon::State state)
{
    return base().availableSizes(mode, state);
}

QString SymbolicIconEngine::iconName()
{
    return m_iconName;
}

bool SymbolicIconEngine::isNull()
{
    return base().isNull();
}

QString SymbolicIconEngine::key() const
{
    return QStringLiteral("ThemeMyGnomeSymbolic");
}

QIconEngine *SymbolicIconEngine::clone() const
{
    return new SymbolicIconEngine(m_iconName);
}
