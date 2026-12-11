// Draws a window with every kind of widget, and its menu, into PNG files: the window over a colorful backdrop, so a
// translucent scheme shows what is behind it. With a second qt.conf after the output folder, it then puts that file
// in place of THEME_MY_GNOME_QT_CONFIG's and draws the window again, as the extension changes the look of open apps.
// With --show, it only opens the window, as an app on the desktop.
#include <QApplication>
#include <QCheckBox>
#include <QComboBox>
#include <QDialog>
#include <QDialogButtonBox>
#include <QAbstractItemView>
#include <QToolTip>
#include <QVBoxLayout>
#include <QDir>
#include <QElapsedTimer>
#include <QFile>
#include <QGroupBox>
#include <QGridLayout>
#include <QHeaderView>
#include <QLabel>
#include <QLineEdit>
#include <QLinearGradient>
#include <QListWidget>
#include <QMainWindow>
#include <QMenuBar>
#include <QPainter>
#include <QProgressBar>
#include <QPushButton>
#include <QRadioButton>
#include <QSlider>
#include <QSpinBox>
#include <QStatusBar>
#include <QStyle>
#include <QTabWidget>
#include <QTextEdit>
#include <QTimer>
#include <QWindow>
#include <cstdio>
#include <QToolBar>
#include <QToolButton>
#include <QTreeWidget>

namespace {

QImage backdrop(const QSize &size)
{
    QImage image(size, QImage::Format_ARGB32_Premultiplied);
    QPainter painter(&image);
    QLinearGradient gradient(0, 0, size.width(), size.height());
    gradient.setColorAt(0, QColor(0xe0, 0x1b, 0x24));
    gradient.setColorAt(0.5, QColor(0x91, 0x41, 0xac));
    gradient.setColorAt(1, QColor(0x1c, 0x71, 0xd8));
    painter.fillRect(image.rect(), gradient);
    painter.setPen(QPen(QColor(255, 255, 255, 120), 6));
    for (int x = -size.height(); x < size.width(); x += 60)
        painter.drawLine(x, size.height(), x + size.height(), 0);
    return image;
}

void save(QWidget *widget, const QString &path)
{
    const QPixmap content = widget->grab();
    QImage image = backdrop(content.size() + QSize(40, 40));
    QPainter painter(&image);
    painter.drawPixmap(20, 20, content);
    image.save(path);
}

QWidget *controls()
{
    auto *page = new QWidget;
    auto *grid = new QGridLayout(page);

    auto *normal = new QPushButton(QStringLiteral("Normal"));
    auto *primary = new QPushButton(QStringLiteral("Salvar"));
    primary->setDefault(true);
    auto *disabled = new QPushButton(QStringLiteral("Desativado"));
    disabled->setEnabled(false);
    auto *toggled = new QPushButton(QStringLiteral("Alternado"));
    toggled->setCheckable(true);
    toggled->setChecked(true);
    auto *flat = new QPushButton(QStringLiteral("Plano"));
    flat->setFlat(true);
    auto *menuButton = new QPushButton(QStringLiteral("Com menu"));
    menuButton->setMenu(new QMenu(menuButton));
    grid->addWidget(normal, 0, 0);
    grid->addWidget(primary, 0, 1);
    grid->addWidget(disabled, 0, 2);
    grid->addWidget(toggled, 1, 0);
    grid->addWidget(flat, 1, 1);
    grid->addWidget(menuButton, 1, 2);

    auto *field = new QLineEdit(QStringLiteral("Texto digitado"));
    field->setObjectName(QStringLiteral("focused"));
    auto *empty = new QLineEdit;
    empty->setPlaceholderText(QStringLiteral("Dica do campo"));
    auto *combo = new QComboBox;
    combo->setObjectName(QStringLiteral("combo"));
    combo->addItems({QStringLiteral("Opção um"), QStringLiteral("Opção dois")});
    auto *editableCombo = new QComboBox;
    editableCombo->setEditable(true);
    editableCombo->addItem(QStringLiteral("Editável"));
    auto *spin = new QSpinBox;
    spin->setValue(42);
    auto *disabledField = new QLineEdit(QStringLiteral("Desativado"));
    disabledField->setEnabled(false);
    grid->addWidget(field, 2, 0);
    grid->addWidget(empty, 2, 1);
    grid->addWidget(disabledField, 2, 2);
    grid->addWidget(combo, 3, 0);
    grid->addWidget(editableCombo, 3, 1);
    grid->addWidget(spin, 3, 2);

    auto *checks = new QGroupBox(QStringLiteral("Escolhas"));
    auto *checksLayout = new QGridLayout(checks);
    auto *checked = new QCheckBox(QStringLiteral("Marcada"));
    checked->setChecked(true);
    auto *partial = new QCheckBox(QStringLiteral("Parcial"));
    partial->setTristate(true);
    partial->setCheckState(Qt::PartiallyChecked);
    auto *radioOn = new QRadioButton(QStringLiteral("Ligada"));
    radioOn->setChecked(true);
    checksLayout->addWidget(new QCheckBox(QStringLiteral("Desmarcada")), 0, 0);
    checksLayout->addWidget(checked, 0, 1);
    checksLayout->addWidget(partial, 0, 2);
    checksLayout->addWidget(radioOn, 1, 0);
    checksLayout->addWidget(new QRadioButton(QStringLiteral("Desligada")), 1, 1);
    grid->addWidget(checks, 4, 0, 1, 3);

    auto *slider = new QSlider(Qt::Horizontal);
    slider->setValue(60);
    auto *progress = new QProgressBar;
    progress->setValue(45);
    grid->addWidget(slider, 5, 0, 1, 2);
    grid->addWidget(progress, 5, 2);

    auto *list = new QListWidget;
    for (int index = 1; index <= 30; ++index)
        list->addItem(QStringLiteral("Item da lista %1").arg(index));
    list->setCurrentRow(2);
    auto *tree = new QTreeWidget;
    tree->setHeaderLabels({QStringLiteral("Nome"), QStringLiteral("Tamanho")});
    for (int index = 1; index <= 4; ++index) {
        auto *item = new QTreeWidgetItem(tree, {QStringLiteral("Pasta %1").arg(index), QStringLiteral("%1 MB").arg(index * 12)});
        new QTreeWidgetItem(item, {QStringLiteral("arquivo.txt"), QStringLiteral("4 kB")});
    }
    tree->expandAll();
    grid->addWidget(list, 6, 0);
    grid->addWidget(tree, 6, 1, 1, 2);
    return page;
}

} // namespace

int main(int argc, char **argv)
{
    QApplication application(argc, argv);
    const bool showOnly = argc > 1 && qstrcmp(argv[1], "--show") == 0;
    const QString output = argc > 1 && !showOnly ? QString::fromLocal8Bit(argv[1]) : QDir::currentPath();

    QMainWindow window;
    window.setWindowTitle(QStringLiteral("Galeria"));
    QMenu *file = window.menuBar()->addMenu(QStringLiteral("Arquivo"));
    file->addAction(QIcon::fromTheme(QStringLiteral("document-new")), QStringLiteral("Novo"));
    file->addAction(QIcon::fromTheme(QStringLiteral("document-open")), QStringLiteral("Abrir…"));
    file->addSeparator();
    QAction *option = file->addAction(QStringLiteral("Mostrar barra lateral"));
    option->setCheckable(true);
    option->setChecked(true);
    file->addAction(QStringLiteral("Desativada"))->setEnabled(false);
    file->addSeparator();
    file->addAction(QIcon::fromTheme(QStringLiteral("application-exit")), QStringLiteral("Sair"));
    window.menuBar()->addMenu(QStringLiteral("Editar"));
    window.menuBar()->addMenu(QStringLiteral("Ajuda"));
    QToolBar *toolbar = window.addToolBar(QStringLiteral("Ferramentas"));
    toolbar->addAction(QIcon::fromTheme(QStringLiteral("document-new")), QStringLiteral("Novo"));
    toolbar->addAction(QIcon::fromTheme(QStringLiteral("document-save")), QStringLiteral("Salvar"));
    toolbar->addSeparator();
    QAction *bold = toolbar->addAction(QIcon::fromTheme(QStringLiteral("format-text-bold")), QStringLiteral("Negrito"));
    bold->setCheckable(true);
    bold->setChecked(true);

    auto *tabs = new QTabWidget;
    tabs->addTab(controls(), QStringLiteral("Controles"));
    auto *text = new QTextEdit(QStringLiteral("Um texto longo para o editor."));
    tabs->addTab(text, QStringLiteral("Texto"));
    tabs->addTab(new QLabel(QStringLiteral("Vazia")), QStringLiteral("Outra"));
    window.setCentralWidget(tabs);
    window.statusBar()->showMessage(QStringLiteral("Pronto · estilo %1").arg(application.style()->objectName()));
    window.resize(860, 760);
    window.show();
    window.findChild<QLineEdit *>(QStringLiteral("focused"))->setFocus(Qt::TabFocusReason);
    if (showOnly) {
        // What the desktop got, for checking a translucent scheme: whether the window has an alpha channel.
        QTimer::singleShot(1000, [&window] {
            std::printf("alpha %d translucent %d\n", window.windowHandle()->format().alphaBufferSize(), window.testAttribute(Qt::WA_TranslucentBackground));
            std::fflush(stdout);
        });
        return application.exec();
    }
    application.processEvents();

    save(&window, output + QStringLiteral("/window.png"));
    file->adjustSize();
    file->setActiveAction(option);
    save(file, output + QStringLiteral("/menu.png"));
    file->hide();

    // The popups that float over the window: a combo box's list, a tooltip and a dialog.
    auto *combo = window.findChild<QComboBox *>(QStringLiteral("combo"));
    combo->showPopup();
    application.processEvents();
    save(combo->view()->window(), output + QStringLiteral("/combo.png"));
    combo->hidePopup();
    QToolTip::showText(window.mapToGlobal(QPoint(40, 40)), QStringLiteral("Uma dica de ferramenta"), &window);
    application.processEvents();
    for (QWidget *top : QApplication::topLevelWidgets()) {
        if (top->inherits("QTipLabel") && top->isVisible())
            save(top, output + QStringLiteral("/tooltip.png"));
    }
    QToolTip::hideText();
    QDialog dialog(&window);
    dialog.setWindowTitle(QStringLiteral("Diálogo"));
    auto *dialogLayout = new QVBoxLayout(&dialog);
    dialogLayout->addWidget(new QLabel(QStringLiteral("Um diálogo modal sobre a janela.")));
    dialogLayout->addWidget(new QLineEdit(QStringLiteral("Campo")));
    dialogLayout->addWidget(new QDialogButtonBox(QDialogButtonBox::Ok | QDialogButtonBox::Cancel));
    dialog.show();
    application.processEvents();
    save(&dialog, output + QStringLiteral("/dialog.png"));
    dialog.hide();

    if (argc > 2) {
        const QString target = qEnvironmentVariable("THEME_MY_GNOME_QT_CONFIG");
        const QString replacement = target + QStringLiteral(".new");
        QFile::remove(replacement);
        QFile::copy(QString::fromLocal8Bit(argv[2]), replacement);
        QFile::remove(target);
        QFile::rename(replacement, target);
        QElapsedTimer waited;
        waited.start();
        while (waited.elapsed() < 1500)
            application.processEvents(QEventLoop::AllEvents, 50);
        save(&window, output + QStringLiteral("/window-changed.png"));
    }
    return 0;
}
