# A window with every kind of widget, drawn into PNG files without a screen, to see Theme My GNOME's Qt style:
#   cmake -B build -DQT_MAJOR=6 && cmake --build build
#   QT_QPA_PLATFORM=offscreen QT_QPA_PLATFORMTHEME=thememygnome QT_PLUGIN_PATH=<qt_theme build>/plugins \
#   THEME_MY_GNOME_QT_CONFIG=<a qt.conf> build/qt_gallery <output folder>
cmake_minimum_required(VERSION 3.16)
project(qt_gallery LANGUAGES CXX)
set(QT_MAJOR 6 CACHE STRING "The Qt major version to build for: 5 or 6")
set(CMAKE_CXX_STANDARD 17)
find_package(Qt${QT_MAJOR} REQUIRED COMPONENTS Widgets)
add_executable(qt_gallery qt_gallery.cpp)
target_link_libraries(qt_gallery PRIVATE Qt${QT_MAJOR}::Widgets)
