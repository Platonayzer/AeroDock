cmake_minimum_required(VERSION 3.16)

# AeroDock — P0 skeleton build.
# The plasmoid itself is pure QML; the CMake project only packages it
# (plasma_install_package is provided by libplasma/KF6::Plasma, see
#  https://develop.kde.org/docs/plasma/widget/ and plasma-workspace
#  applets/*/CMakeLists.txt at Plasma 6.0-6.3).
project(aerodock LANGUAGES NONE)

set(QT_MIN_VERSION "6.6.0")
set(KF6_MIN_VERSION "6.0.0")

find_package(ECM ${KF6_MIN_VERSION} REQUIRED NO_MODULE)
set(CMAKE_MODULE_PATH ${ECM_MODULE_PATH} ${CMAKE_CURRENT_SOURCE_DIR}/cmake)

include(KDEInstallDirs)
include(KDECMakeSettings)

# Read the plugin id from metadata.json so the install dir always matches
# the KPlugin.Id (same pattern used by plasma-panel-colorizer and other
# third-party Plasma 6 widgets).
file(READ ${CMAKE_CURRENT_SOURCE_DIR}/package/metadata.json METADATA)
string(JSON PLUGIN_ID GET ${METADATA} KPlugin Id)
message(STATUS "AeroDock plugin id: ${PLUGIN_ID}")

find_package(Plasma ${KF6_MIN_VERSION} REQUIRED)
plasma_install_package(package ${PLUGIN_ID})

# P0 intentionally ships no C++ sources; src/ is reserved for optional
# native components in later stages (see docs/02-architecture.md, ADR-003).
