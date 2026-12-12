#include "decoration.h"

#include <QFile>
#include <QFileInfo>
#include <QGuiApplication>
#include <QHash>
#include <QIcon>
#include <QImage>
#include <QPixmapCache>
#include <QPainter>
#include <QPalette>
#include <QWindow>
#include <QtWaylandClient/private/qwaylandwindow_p.h>
#include <qpa/qwindowsysteminterface.h>

#include "../scheme_file/scheme_file.h"

using QtWaylandClient::QWaylandInputDevice;

namespace {

/** As libadwaita draws its windows' title bars. */
constexpr qreal TITLE_HEIGHT = 38;
constexpr qreal BUTTON_SIZE = 24;
constexpr qreal BUTTON_SPACING = 10;
constexpr qreal BUTTON_EDGE = 8;
constexpr qreal GLYPH = 4.5;
constexpr int DOUBLE_CLICK_MS = 400;

QString buttonIconName(Decoration::Button button, bool maximized)
{
    switch (button) {
    case Decoration::Button::Minimize:
        return QStringLiteral("window-minimize-symbolic");
    case Decoration::Button::Maximize:
        return maximized ? QStringLiteral("window-restore-symbolic") : QStringLiteral("window-maximize-symbolic");
    case Decoration::Button::Close:
        return QStringLiteral("window-close-symbolic");
    case Decoration::Button::None:
        return {};
    }
    return {};
}

/** Below this saturation a color is a symbolic icon's gray, painted in the ink; above it, a colored detail, kept. */
constexpr qreal GRAY = 0.25;
constexpr int ICON_SIZE = 14;

/** An icon theme's index: the themes it inherits and the size of each of its folders. */
struct ThemeIndex {
    QStringList inherits;
    QList<QPair<QString, int>> directories;
};

ThemeIndex readIndex(const QString &path)
{
    QFile file(path);
    ThemeIndex index;
    if (!file.open(QIODevice::ReadOnly | QIODevice::Text))
        return index;
    QStringList directories;
    QHash<QString, int> sizes;
    QString section;
    while (!file.atEnd()) {
        const QString line = QString::fromUtf8(file.readLine()).trimmed();
        if (line.startsWith(QLatin1Char('[')) && line.endsWith(QLatin1Char(']'))) {
            section = line.mid(1, line.size() - 2);
            continue;
        }
        const int equals = line.indexOf(QLatin1Char('='));
        if (equals < 0)
            continue;
        const QString key = line.left(equals).trimmed();
        const QString value = line.mid(equals + 1).trimmed();
        if (section == QLatin1String("Icon Theme")) {
            if (key == QLatin1String("Inherits"))
                index.inherits = value.split(QLatin1Char(','), Qt::SkipEmptyParts);
            else if (key == QLatin1String("Directories") || key == QLatin1String("ScaledDirectories"))
                directories += value.split(QLatin1Char(','), Qt::SkipEmptyParts);
        } else if (key == QLatin1String("Size")) {
            sizes.insert(section, value.toInt());
        }
    }
    for (const QString &directory : directories)
        index.directories.append({directory.trimmed(), sizes.value(directory.trimmed(), 16)});
    for (QString &parent : index.inherits)
        parent = parent.trimmed();
    return index;
}

/**
 * The file of an icon in the named theme, as a lookup finds it: the nearest theme in the chain that has it, at the
 * size nearest the buttons', SVG first. Looked up here, not through Qt's icon lookup: a process that outlives a theme
 * change (KDE's file dialogs are drawn by xdg-desktop-portal-kde) keeps the icons it looked up first, and KDE apps
 * look icons up through KDE's own loader, which may answer from another theme.
 */
QString themedIconPath(const QString &theme, const QString &name)
{
    static QHash<QString, QString> found;
    const QString key = theme + QLatin1Char('\n') + name;
    const auto cached = found.constFind(key);
    if (cached != found.constEnd())
        return cached.value();
    QStringList queue = {theme};
    QStringList seen;
    QString path;
    while (!queue.isEmpty() && path.isEmpty() && seen.size() < 8) {
        const QString current = queue.takeFirst();
        if (current.isEmpty() || seen.contains(current))
            continue;
        seen.append(current);
        int best = INT_MAX;
        QStringList parents;
        for (const QString &root : QIcon::themeSearchPaths()) {
            const QString base = root + QLatin1Char('/') + current;
            if (!QFileInfo::exists(base + QLatin1String("/index.theme")))
                continue;
            const ThemeIndex index = readIndex(base + QLatin1String("/index.theme"));
            if (parents.isEmpty())
                parents = index.inherits;
            for (const auto &[directory, size] : index.directories) {
                for (const QLatin1String extension : {QLatin1String(".svg"), QLatin1String(".png")}) {
                    const QString candidate = base + QLatin1Char('/') + directory + QLatin1Char('/') + name + extension;
                    const int distance = qAbs(size - ICON_SIZE) * 2 + (extension == QLatin1String(".png") ? 1 : 0);
                    if (distance < best && QFileInfo::exists(candidate)) {
                        best = distance;
                        path = candidate;
                    }
                }
            }
        }
        queue += parents;
        if (queue.isEmpty() && !seen.contains(QLatin1String("hicolor")))
            queue.append(QStringLiteral("hicolor"));
    }
    found.insert(key, path);
    return path;
}

/** The icon's file drawn at the buttons' size, its gray in the ink, as symbolic icons are drawn. */
QPixmap themedPixmap(const QString &path, const QColor &ink, qreal scale)
{
    const QString key = QStringLiteral("theme-my-gnome-decoration:%1:%2:%3").arg(path).arg(ink.rgba()).arg(scale);
    QPixmap cached;
    if (QPixmapCache::find(key, &cached))
        return cached;
    QImage image = QIcon(path).pixmap(QSize(ICON_SIZE, ICON_SIZE), scale).toImage().convertToFormat(QImage::Format_ARGB32);
    for (int y = 0; y < image.height(); ++y) {
        auto *line = reinterpret_cast<QRgb *>(image.scanLine(y));
        for (int x = 0; x < image.width(); ++x) {
            const QRgb pixel = line[x];
            if (qAlpha(pixel) == 0 || QColor::fromRgb(pixel).hslSaturationF() >= GRAY)
                continue;
            line[x] = qRgba(ink.red(), ink.green(), ink.blue(), qAlpha(pixel));
        }
    }
    QPixmap pixmap = QPixmap::fromImage(image);
    pixmap.setDevicePixelRatio(scale);
    QPixmapCache::insert(key, pixmap);
    return pixmap;
}

QColor layer(QColor color, qreal alpha)
{
    color.setAlphaF(alpha);
    return color;
}

/** The buttons GNOME's button-layout names on one side, in order; the app menu has no button here. */
QList<Decoration::Button> buttons(const QString &side)
{
    QList<Decoration::Button> list;
    for (const QString &name : side.split(QLatin1Char(','))) {
        const QString button = name.trimmed();
        if (button == QLatin1String("minimize"))
            list.append(Decoration::Button::Minimize);
        else if (button == QLatin1String("maximize"))
            list.append(Decoration::Button::Maximize);
        else if (button == QLatin1String("close"))
            list.append(Decoration::Button::Close);
    }
    return list;
}

} // namespace

Decoration::Decoration()
{
    const QtScheme scheme = SchemeFile::read(SchemeFile::path());
    const QString layout = scheme.valid ? scheme.buttonLayout : QStringLiteral(":close");
    const int colon = layout.indexOf(QLatin1Char(':'));
    m_left = buttons(colon < 0 ? QString() : layout.left(colon));
    m_right = buttons(colon < 0 ? layout : layout.mid(colon + 1));
    m_opacity = scheme.valid ? scheme.opacity / 100.0 : 1.0;
}

bool Decoration::isTiled() const
{
    return window()->windowStates() & (Qt::WindowMaximized | Qt::WindowFullScreen);
}

QMargins Decoration::margins(MarginsType marginsType) const
{
    // No shadow around the window: it would be part of the window's surface yet outside the window GNOME sees, and a
    // window placed (tiled) before Qt tells that ends up smaller than its place, with the shadow around it.
    if (marginsType == ShadowsOnly)
        return QMargins();
    return QMargins(0, int(TITLE_HEIGHT), 0, 0);
}

QRectF Decoration::titleBar() const
{
    const QRect frame = waylandWindow()->windowContentGeometry();
    return QRectF(frame.left(), frame.top(), frame.width(), TITLE_HEIGHT);
}

QRectF Decoration::buttonRect(Button button) const
{
    const QRectF bar = titleBar();
    const qreal top = bar.top() + (TITLE_HEIGHT - BUTTON_SIZE) / 2;
    const qsizetype right = m_right.indexOf(button);
    if (right >= 0) {
        const qreal x = bar.right() - BUTTON_EDGE - BUTTON_SIZE - (m_right.size() - 1 - right) * (BUTTON_SIZE + BUTTON_SPACING);
        return QRectF(x, top, BUTTON_SIZE, BUTTON_SIZE);
    }
    const qsizetype left = m_left.indexOf(button);
    if (left >= 0)
        return QRectF(bar.left() + BUTTON_EDGE + left * (BUTTON_SIZE + BUTTON_SPACING), top, BUTTON_SIZE, BUTTON_SIZE);
    return QRectF();
}

Decoration::Button Decoration::buttonAt(const QPointF &local) const
{
    for (const Button button : {Button::Minimize, Button::Maximize, Button::Close}) {
        // A little larger than drawn, as GNOME's are easy to hit.
        if (buttonRect(button).adjusted(-4, -6, 4, 6).contains(local))
            return button;
    }
    return Button::None;
}

Qt::Edges Decoration::edgesAt(const QPointF &local) const
{
    if (isTiled())
        return {};
    const QRect frame = waylandWindow()->windowContentGeometry();
    // A few pixels of the window itself: there is no shadow around it to catch.
    constexpr int grip = 4;
    Qt::Edges edges;
    if (local.x() < frame.left() + grip)
        edges |= Qt::LeftEdge;
    if (local.x() > frame.right() - grip)
        edges |= Qt::RightEdge;
    if (local.y() < frame.top() + grip)
        edges |= Qt::TopEdge;
    if (local.y() > frame.bottom() - grip)
        edges |= Qt::BottomEdge;
    return edges;
}

void Decoration::repaint()
{
    // The window draws its title bar again with its next frame.
    update();
    window()->requestUpdate();
}

void Decoration::setHovered(Button button)
{
    if (m_hovered == button)
        return;
    m_hovered = button;
    repaint();
}

void Decoration::press(Button button)
{
    switch (button) {
    case Button::Minimize:
        window()->setWindowStates(window()->windowStates() | Qt::WindowMinimized);
        break;
    case Button::Maximize:
        window()->setWindowStates(window()->windowStates() ^ Qt::WindowMaximized);
        break;
    case Button::Close:
        QWindowSystemInterface::handleCloseEvent(window());
        break;
    case Button::None:
        break;
    }
}

bool Decoration::handleMouse(QWaylandInputDevice *inputDevice, const QPointF &local, const QPointF &global, Qt::MouseButtons buttons,
                             Qt::KeyboardModifiers modifiers)
{
    Q_UNUSED(global);
    Q_UNUSED(modifiers);
    const QRect frame = waylandWindow()->windowContentGeometry();
    const bool inTitle = titleBar().contains(local);
    const Qt::Edges edges = edgesAt(local);
    if (!inTitle && !edges && frame.contains(local.toPoint())) {
        // Over the app's own content.
        setHovered(Button::None);
        waylandWindow()->restoreMouseCursor(inputDevice);
        setMouseButtons(buttons);
        return false;
    }

    const Button button = edges ? Button::None : buttonAt(local);
    setHovered(button);
    if (edges) {
        static const QHash<int, Qt::CursorShape> shapes = {
            {Qt::LeftEdge, Qt::SizeHorCursor}, {Qt::RightEdge, Qt::SizeHorCursor}, {Qt::TopEdge, Qt::SizeVerCursor},
            {Qt::BottomEdge, Qt::SizeVerCursor}, {Qt::TopEdge | Qt::LeftEdge, Qt::SizeFDiagCursor},
            {Qt::BottomEdge | Qt::RightEdge, Qt::SizeFDiagCursor}, {Qt::TopEdge | Qt::RightEdge, Qt::SizeBDiagCursor},
            {Qt::BottomEdge | Qt::LeftEdge, Qt::SizeBDiagCursor},
        };
        waylandWindow()->applyCursor(inputDevice, QCursor(shapes.value(int(edges), Qt::ArrowCursor)));
        if (isLeftClicked(buttons))
            startResize(inputDevice, edges, buttons);
    } else {
        waylandWindow()->restoreMouseCursor(inputDevice);
        if (button != Button::None) {
            // A button acts when released over it, as GNOME's do.
            if (isLeftClicked(buttons)) {
                m_pressed = button;
                repaint();
            } else if (isLeftReleased(buttons)) {
                const Button pressed = m_pressed;
                m_pressed = Button::None;
                repaint();
                if (pressed == button)
                    press(button);
            }
        } else if (isLeftClicked(buttons)) {
            if (m_lastClick.isValid() && m_lastClick.elapsed() < DOUBLE_CLICK_MS) {
                m_lastClick.invalidate();
                press(Button::Maximize);
            } else {
                m_lastClick.start();
                startMove(inputDevice, buttons);
            }
        } else if (isRightClicked(buttons)) {
            showWindowMenu(inputDevice);
        } else if (isLeftReleased(buttons) && m_pressed != Button::None) {
            m_pressed = Button::None;
            repaint();
        }
    }
    setMouseButtons(buttons);
    return true;
}

bool Decoration::handleTouch(QWaylandInputDevice *inputDevice, const QPointF &local, const QPointF &global, QEventPoint::State state,
                             Qt::KeyboardModifiers modifiers)
{
    Q_UNUSED(global);
    Q_UNUSED(modifiers);
    if (!titleBar().contains(local))
        return false;
    const Button button = buttonAt(local);
    if (state == QEventPoint::Pressed && button == Button::None)
        startMove(inputDevice, Qt::LeftButton);
    else if (state == QEventPoint::Released && button != Button::None)
        press(button);
    return true;
}

void Decoration::drawButton(QPainter &painter, Button button, const QString &iconTheme) const
{
    const QRectF rect = buttonRect(button);
    if (rect.isNull())
        return;
    const QPalette palette = QGuiApplication::palette();
    const QColor ink = palette.color(QPalette::Active, QPalette::WindowText);
    const qreal level = m_pressed == button ? 0.30 : (m_hovered == button ? 0.15 : 0.10);
    painter.setPen(Qt::NoPen);
    painter.setBrush(layer(ink, level));
    painter.drawEllipse(rect);

    const QPointF center = rect.center();
    const bool maximized = window()->windowStates() & Qt::WindowMaximized;
    const QString iconName = buttonIconName(button, maximized);
    const QString path = iconTheme.isEmpty() ? QString() : themedIconPath(iconTheme, iconName);
    const qreal scale = painter.device() != nullptr ? painter.device()->devicePixelRatioF() : 1.0;
    // The theme the extension applied; the app's own lookup where it named none.
    const QIcon icon = path.isEmpty() ? QIcon::fromTheme(iconName) : QIcon();
    if (!path.isEmpty() || !icon.isNull()) {
        const QPixmap pixmap = path.isEmpty() ? icon.pixmap(QSize(ICON_SIZE, ICON_SIZE)) : themedPixmap(path, ink, scale);
        painter.save();
        painter.setOpacity(waylandWindow()->isActive() ? 1.0 : 0.6);
        painter.drawPixmap(QRectF(center.x() - 7, center.y() - 7, 14, 14), pixmap, QRectF(pixmap.rect()));
        painter.restore();
        return;
    }

    painter.setPen(QPen(layer(ink, waylandWindow()->isActive() ? 1.0 : 0.6), 1.5, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
    painter.setBrush(Qt::NoBrush);
    switch (button) {
    case Button::Minimize:
        painter.drawLine(QPointF(center.x() - GLYPH, center.y() + GLYPH - 1), QPointF(center.x() + GLYPH, center.y() + GLYPH - 1));
        break;
    case Button::Maximize:
        if (maximized) {
            painter.drawRect(QRectF(center.x() - GLYPH, center.y() - GLYPH + 2, 2 * GLYPH - 2, 2 * GLYPH - 2));
            painter.drawPolyline(QPolygonF({QPointF(center.x() - GLYPH + 2, center.y() - GLYPH), QPointF(center.x() + GLYPH, center.y() - GLYPH),
                                            QPointF(center.x() + GLYPH, center.y() + GLYPH - 2)}));
        } else {
            painter.drawRect(QRectF(center.x() - GLYPH, center.y() - GLYPH, 2 * GLYPH, 2 * GLYPH));
        }
        break;
    case Button::Close:
        painter.drawLine(QPointF(center.x() - GLYPH, center.y() - GLYPH), QPointF(center.x() + GLYPH, center.y() + GLYPH));
        painter.drawLine(QPointF(center.x() + GLYPH, center.y() - GLYPH), QPointF(center.x() - GLYPH, center.y() + GLYPH));
        break;
    case Button::None:
        break;
    }
}

void Decoration::paint(QPaintDevice *device)
{
    const QtScheme scheme = SchemeFile::read(SchemeFile::path());
    QPainter painter(device);
    painter.setRenderHint(QPainter::Antialiasing);
    painter.setCompositionMode(QPainter::CompositionMode_Source);
    painter.fillRect(QRect(QPoint(), QSize(device->width(), device->height())), Qt::transparent);
    painter.setCompositionMode(QPainter::CompositionMode_SourceOver);

    // Keep the title bar square; Tile My GNOME owns the window-corner shape.
    const QPalette palette = QGuiApplication::palette();
    const QRectF bar = titleBar();
    painter.setPen(Qt::NoPen);
    painter.setBrush(layer(palette.color(QPalette::Active, QPalette::Window), m_opacity));
    painter.setCompositionMode(QPainter::CompositionMode_Source);
    painter.drawRect(bar);
    painter.setCompositionMode(QPainter::CompositionMode_SourceOver);

    const bool active = waylandWindow()->isActive();
    const QColor ink = palette.color(QPalette::Active, QPalette::WindowText);
    QFont font = QGuiApplication::font();
    font.setBold(true);
    painter.setFont(font);
    painter.setPen(layer(ink, active ? 1.0 : 0.6));
    // Centred on the window, clear of the buttons on either side.
    const qreal sides = BUTTON_EDGE + qMax(m_left.size(), m_right.size()) * (BUTTON_SIZE + BUTTON_SPACING) + 8;
    const QRectF titleArea = bar.adjusted(sides, 0, -sides, 0);
    const QString title = painter.fontMetrics().elidedText(window()->title(), Qt::ElideRight, int(titleArea.width()));
    painter.drawText(titleArea, Qt::AlignCenter, title);

    for (const Button button : {Button::Minimize, Button::Maximize, Button::Close})
        drawButton(painter, button, scheme.valid ? scheme.iconTheme : QString());
}
