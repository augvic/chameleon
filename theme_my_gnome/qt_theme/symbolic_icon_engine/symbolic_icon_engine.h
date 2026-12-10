#pragma once

#include <QIcon>
#include <QIconEngine>
#include <QScopedPointer>

/**
 * A symbolic icon (one whose name ends in "-symbolic") painted in the text color, as GTK paints them: icon themes
 * draw them in a fixed gray, dark whatever the scheme, for the toolkit to recolor. Only the gray is repainted; colored
 * details stay. Plain Qt apps get theirs from here; KDE apps recolor through KDE's icon loader instead.
 */
class SymbolicIconEngine : public QIconEngine {
public:
    explicit SymbolicIconEngine(const QString &iconName);

    /** Whether icon lookups are being made for a SymbolicIconEngine: the platform theme then leaves them to Qt. */
    static bool isLooking();

    void paint(QPainter *painter, const QRect &rect, QIcon::Mode mode, QIcon::State state) override;
    QSize actualSize(const QSize &size, QIcon::Mode mode, QIcon::State state) override;
    QPixmap pixmap(const QSize &size, QIcon::Mode mode, QIcon::State state) override;
    QPixmap scaledPixmap(const QSize &size, QIcon::Mode mode, QIcon::State state, qreal scale) override;
    QList<QSize> availableSizes(QIcon::Mode mode, QIcon::State state) override;
    QString iconName() override;
    bool isNull() override;
    QString key() const override;
    QIconEngine *clone() const override;

private:
    QIcon base() const;

    QString m_iconName;
    mutable QIcon m_base;
};
