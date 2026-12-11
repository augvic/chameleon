#pragma once

#include <QProxyStyle>
#include <QSet>

#include "../scheme_file/scheme_file.h"

/**
 * Theme My GNOME's Qt style: Fusion's layout, drawn flat as GNOME's own apps are. Every surface is a layer of the
 * scheme's text over what is behind it, the default button and selections take the accent, and nothing has a
 * gradient, a bevel or a shadow. While the scheme is translucent, app windows show the desktop through their
 * background, which GNOME Shell blurs.
 */
class FlatStyle : public QProxyStyle {
    Q_OBJECT

public:
    FlatStyle();

    void polish(QApplication *application) override;
    void unpolish(QApplication *application) override;
    void polish(QWidget *widget) override;
    void unpolish(QWidget *widget) override;
    QPalette standardPalette() const override;

    void drawPrimitive(PrimitiveElement element, const QStyleOption *option, QPainter *painter, const QWidget *widget = nullptr) const override;
    void drawControl(ControlElement element, const QStyleOption *option, QPainter *painter, const QWidget *widget = nullptr) const override;
    void drawComplexControl(ComplexControl control, const QStyleOptionComplex *option, QPainter *painter, const QWidget *widget = nullptr) const override;
    QRect subControlRect(ComplexControl control, const QStyleOptionComplex *option, SubControl subControl, const QWidget *widget = nullptr) const override;
    int pixelMetric(PixelMetric metric, const QStyleOption *option = nullptr, const QWidget *widget = nullptr) const override;
    int styleHint(StyleHint hint, const QStyleOption *option = nullptr, const QWidget *widget = nullptr, QStyleHintReturn *returnData = nullptr) const override;

protected:
    bool eventFilter(QObject *object, QEvent *event) override;

private:
    void reload();
    /** Whether this app's windows and popups let the desktop show through: a translucent scheme, no opaque app. */
    bool isTranslucent() const;
    /** Menus, combo box lists and tooltips: the windows that float over an app's own. */
    static bool isPopup(const QWidget *widget);
    /** A popup's background at the scheme's opacity, when the popup can show what is behind it. */
    QColor popupBackground(const QColor &color, const QWidget *widget) const;
    bool wantsTranslucency(const QWidget *widget) const;
    void paintWindowBackground(QWidget *window, const QRect &area) const;

    void drawButtonPanel(const QStyleOption *option, QPainter *painter, bool flat, bool accent) const;
    void drawFieldPanel(const QStyleOption *option, QPainter *painter, const QRect &rect) const;
    void drawFocusRing(const QStyleOption *option, QPainter *painter, const QRect &rect, qreal radius) const;
    void drawCheck(const QStyleOption *option, QPainter *painter, bool radio) const;
    void drawScrollBar(const QStyleOptionComplex *option, QPainter *painter, const QWidget *widget) const;
    void drawSlider(const QStyleOptionComplex *option, QPainter *painter, const QWidget *widget) const;
    void drawComboBox(const QStyleOptionComplex *option, QPainter *painter, const QWidget *widget) const;
    void drawSpinBox(const QStyleOptionComplex *option, QPainter *painter, const QWidget *widget) const;
    QRect scrollBarRect(const QStyleOptionComplex *option, SubControl subControl) const;

    QtScheme m_scheme;
    QSet<QWidget *> m_translucent;
    /** Translucent windows given the see-through palette here, given it again when the scheme changes. */
    QSet<QWidget *> m_ownPalette;
};
