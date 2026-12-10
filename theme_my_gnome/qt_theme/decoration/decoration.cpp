#include "decoration.h"

#include <QGuiApplication>
#include <QIcon>
#include <QPainter>
#include <QPainterPath>
#include <QPalette>
#include <QWindow>
#include <QtWaylandClient/private/qwaylandwindow_p.h>
#include <qpa/qwindowsysteminterface.h>

#include "../scheme_file/scheme_file.h"

using QtWaylandClient::QWaylandInputDevice;

namespace {

/** As libadwaita draws its windows' title bars. */
constexpr qreal TITLE_HEIGHT = 38;
constexpr qreal CORNER_RADIUS = 12;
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

void Decoration::drawButton(QPainter &painter, Button button) const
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
    const QIcon icon = QIcon::fromTheme(buttonIconName(button, maximized));
    if (!icon.isNull()) {
        const QPixmap pixmap = icon.pixmap(QSize(14, 14));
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
    m_cornerRadius = scheme.valid ? scheme.windowRadius : CORNER_RADIUS;

    QPainter painter(device);
    painter.setRenderHint(QPainter::Antialiasing);
    painter.setCompositionMode(QPainter::CompositionMode_Source);
    painter.fillRect(QRect(QPoint(), QSize(device->width(), device->height())), Qt::transparent);
    painter.setCompositionMode(QPainter::CompositionMode_SourceOver);

    // The title bar, rounded at the top unless the window fills the screen, in the window's own color.
    const QPalette palette = QGuiApplication::palette();
    const qreal radius = isTiled() ? 0 : m_cornerRadius;
    const QRectF bar = titleBar();
    QPainterPath shape;
    shape.addRoundedRect(bar.adjusted(0, 0, 0, radius), radius, radius);
    QPainterPath below;
    below.addRect(QRectF(bar.left(), bar.bottom(), bar.width(), radius));
    painter.setPen(Qt::NoPen);
    painter.setBrush(layer(palette.color(QPalette::Active, QPalette::Window), m_opacity));
    painter.setCompositionMode(QPainter::CompositionMode_Source);
    painter.drawPath(shape.subtracted(below));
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
        drawButton(painter, button);
}
