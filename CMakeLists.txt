cmake_minimum_required(VERSION 3.24)
project(CyNAM VERSION 0.1.0 LANGUAGES CXX)
include(GNUInstallDirs)
include(CMakePackageConfigHelpers)
option(CYNAM_BUILD_TESTS "Build the regression tests" ${PROJECT_IS_TOP_LEVEL})
option(CYNAM_BUILD_MEASUREMENTS "Build the cost measurements" OFF)
option(CYNAM_INSTALL "Install the library and its CMake package" ${PROJECT_IS_TOP_LEVEL})

# CyDSP: its sources, or an installed package when the variable is empty.
if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../CyDSP/CMakeLists.txt")
    set(cynam_default_cydsp "${CMAKE_CURRENT_SOURCE_DIR}/../CyDSP")
endif()
set(CYNAM_CYDSP_SOURCE_DIR "${cynam_default_cydsp}" CACHE PATH
    "CyDSP's sources; empty: an installed CyDSP package")
if(NOT TARGET CyDSP::CyDSP)
    if(CYNAM_CYDSP_SOURCE_DIR)
        add_subdirectory("${CYNAM_CYDSP_SOURCE_DIR}" "${CMAKE_CURRENT_BINARY_DIR}/CyDSP")
    else()
        find_package(CyDSP 0.7.0 CONFIG REQUIRED)
    endif()
endif()

add_library(CyNAM STATIC src/Network.cpp)
add_library(CyNAM::CyNAM ALIAS CyNAM)
target_compile_features(CyNAM PUBLIC cxx_std_20)
target_include_directories(CyNAM PUBLIC $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:${CMAKE_INSTALL_INCLUDEDIR}> PRIVATE src)
target_link_libraries(CyNAM PUBLIC CyDSP::CyDSP)
set_target_properties(CyNAM PROPERTIES CXX_EXTENSIONS OFF POSITION_INDEPENDENT_CODE ON)

# For CyNAM's own code only. No instruction set here: CyDSP chooses its own when it runs.
function(cynam_warnings target)
    if(MSVC)
        target_compile_options(${target} PRIVATE /W4 /permissive- /utf-8 /fp:strict)
    else()
        target_compile_options(${target} PRIVATE -Wall -Wextra -Wpedantic -ffp-contract=off)
    endif()
endfunction()
cynam_warnings(CyNAM)

if(CYNAM_INSTALL)
    install(TARGETS CyNAM EXPORT CyNAMTargets ARCHIVE DESTINATION ${CMAKE_INSTALL_LIBDIR})
    install(DIRECTORY include/ DESTINATION ${CMAKE_INSTALL_INCLUDEDIR})
    install(FILES LICENSE DESTINATION ${CMAKE_INSTALL_DATADIR}/CyNAM)
    install(DIRECTORY Documentation DESTINATION ${CMAKE_INSTALL_DATADIR}/CyNAM
        COMPONENT Documentation)
    install(EXPORT CyNAMTargets NAMESPACE CyNAM:: DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/CyNAM)
    configure_package_config_file(cmake/CyNAMConfig.cmake.in CyNAMConfig.cmake
        INSTALL_DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/CyNAM)
    write_basic_package_version_file(CyNAMConfigVersion.cmake COMPATIBILITY SameMinorVersion)
    install(FILES ${CMAKE_CURRENT_BINARY_DIR}/CyNAMConfig.cmake
        ${CMAKE_CURRENT_BINARY_DIR}/CyNAMConfigVersion.cmake
        DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/CyNAM)
endif()
if(CYNAM_BUILD_TESTS)
    enable_testing()
    add_subdirectory(tests)
endif()
if(CYNAM_BUILD_MEASUREMENTS)
    add_executable(cynam_cost measurements/Cost.cpp)
    target_link_libraries(cynam_cost PRIVATE CyNAM::CyNAM)
    cynam_warnings(cynam_cost)
endif()
