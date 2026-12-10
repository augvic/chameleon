#pragma once

#include <QElapsedTimer>
#include <QList>
#include <QtWaylandClient/private/qwaylandabstractdecoration_p.h>

/**
 * Theme My GNOME's title bar for Qt apps on Wayland (QT_WAYLAND_DECORATION=thememygnome), where GNOME leaves windows
 * to draw their own: GNOME's shape, rounded at the top, in the scheme's colors and opacity, with
 * libadwaita's round buttons, which light up under the mouse. The buttons are GNOME's own (the extension writes
 * org.gnome.desktop.wm.preferences' button-layout to qt.conf).
 */
class Decoration : public QtWaylandClient::QWaylandAbstractDecoration {
    Q_OBJECT

public:
    enum class Button { None, Minimize, Maximize, Close };

    Decoration();

    QMargins margins(MarginsType marginsType = Full) const override;
    bool handleMouse(QtWaylandClient::QWaylandInputDevice *inputDevice, const QPointF &local, const QPointF &global,
                     Qt::MouseButtons buttons, Qt::KeyboardModifiers modifiers) override;
    bool handleTouch(QtWaylandClient::QWaylandInputDevice *inputDevice, const QPointF &local, const QPointF &global,
                     QEventPoint::State state, Qt::KeyboardModifiers modifiers) override;

protected:
    void paint(QPaintDevice *device) override;

private:
    QRectF titleBar() const;
    QRectF buttonRect(Button button) const;
    Button buttonAt(const QPointF &local) const;
    Qt::Edges edgesAt(const QPointF &local) const;
    bool isTiled() const;
    void press(Button button);
    void setHovered(Button button);
    void repaint();
    void drawButton(QPainter &painter, Button button) const;

    QList<Button> m_left;
    QList<Button> m_right;
    qreal m_opacity = 1.0;
    qreal m_cornerRadius = 12;
    Button m_hovered = Button::None;
    Button m_pressed = Button::None;
    QElapsedTimer m_lastClick;
};
