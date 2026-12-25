cmake_minimum_required(VERSION 3.20)
project(dd_presentation_proof LANGUAGES CXX)

set(DD_JSON_INCLUDE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../native/out/vendor" CACHE PATH "Pinned json.hpp directory")
if(NOT EXISTS "${DD_JSON_INCLUDE_DIR}/json.hpp")
    message(FATAL_ERROR "Set DD_JSON_INCLUDE_DIR to the pinned native dependency directory")
endif()

add_library(dd_present STATIC src/evaluator.cpp src/route.cpp)
target_compile_features(dd_present PUBLIC cxx_std_17)
target_include_directories(dd_present PUBLIC include PRIVATE "${DD_JSON_INCLUDE_DIR}" src)
set_target_properties(dd_present PROPERTIES POSITION_INDEPENDENT_CODE ON)

option(DD_PORTABLE_UI "Build the opt-in shared UI evaluator" OFF)
if(DD_PORTABLE_UI)
    find_package(Python3 REQUIRED COMPONENTS Interpreter)
    set(DD_UI_CONTRACT "${CMAKE_CURRENT_SOURCE_DIR}/../native/tools/product_contract.py")
    execute_process(COMMAND "${Python3_EXECUTABLE}" -B "${DD_UI_CONTRACT}" --ui-sources
        OUTPUT_VARIABLE DD_UI_SOURCES COMMAND_ERROR_IS_FATAL ANY)
    execute_process(COMMAND "${Python3_EXECUTABLE}" -B "${DD_UI_CONTRACT}" --ui-json-sha
        OUTPUT_VARIABLE DD_UI_JSON_SHA COMMAND_ERROR_IS_FATAL ANY)
    file(SHA256 "${DD_JSON_INCLUDE_DIR}/json.hpp" DD_UI_JSON_ACTUAL_SHA)
    if(NOT DD_UI_JSON_ACTUAL_SHA STREQUAL DD_UI_JSON_SHA)
        message(FATAL_ERROR "Portable UI requires the pinned json.hpp")
    endif()
    list(TRANSFORM DD_UI_SOURCES PREPEND "${CMAKE_CURRENT_SOURCE_DIR}/")
    set(DD_UI_BUILD_SOURCE "${CMAKE_CURRENT_BINARY_DIR}/dd_ui_build_identity.cpp")
    execute_process(COMMAND "${Python3_EXECUTABLE}" -B "${DD_UI_CONTRACT}"
        --emit-ui-source "${DD_UI_BUILD_SOURCE}" COMMAND_ERROR_IS_FATAL ANY)
    file(GLOB_RECURSE DD_UI_INPUTS CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/ui/*")
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
        "${DD_UI_CONTRACT}" "${CMAKE_CURRENT_SOURCE_DIR}/include/dd_ui.h" ${DD_UI_INPUTS})
    add_library(dd_ui STATIC ${DD_UI_SOURCES})
    target_compile_features(dd_ui PUBLIC cxx_std_17)
    target_include_directories(dd_ui PUBLIC ui include PRIVATE ui/fonts "${DD_JSON_INCLUDE_DIR}")
    set_target_properties(dd_ui PROPERTIES POSITION_INDEPENDENT_CODE ON)
    add_library(dd_ui_identity OBJECT "${DD_UI_BUILD_SOURCE}")
    target_compile_features(dd_ui_identity PRIVATE cxx_std_17)
    target_include_directories(dd_ui_identity PRIVATE ui include)
    if(NOT CMAKE_CURRENT_SOURCE_DIR STREQUAL CMAKE_SOURCE_DIR)
        set(DD_UI_PYTHON "${Python3_EXECUTABLE}" PARENT_SCOPE)
        set(DD_UI_CONTRACT "${DD_UI_CONTRACT}" PARENT_SCOPE)
    endif()
endif()

include(CTest)
if(BUILD_TESTING AND NOT EMSCRIPTEN AND CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    if(DD_PORTABLE_UI)
        add_executable(dd-ui-check ui/tests/check.cpp)
        target_include_directories(dd-ui-check PRIVATE "${DD_JSON_INCLUDE_DIR}")
        target_link_libraries(dd-ui-check PRIVATE dd_ui)
        add_test(NAME portable_ui COMMAND dd-ui-check)
    endif()
    add_executable(dd-present-check tests/check.cpp)
    target_include_directories(dd-present-check PRIVATE "${DD_JSON_INCLUDE_DIR}" src)
    target_link_libraries(dd-present-check PRIVATE dd_present)
    add_test(NAME browser_reference COMMAND dd-present-check
        "${DD_PROOF_BUNDLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/browser-reference.json"
        "${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/browser-reference.inputs.json")
    find_program(DD_NODE node REQUIRED)
    add_test(NAME browser_routes COMMAND "${DD_NODE}" "${CMAKE_CURRENT_SOURCE_DIR}/tests/routes.mjs"
        "$<TARGET_FILE:dd-present-check>" "${DD_PROOF_BUNDLE}")
    add_test(NAME clip_first_use COMMAND dd-present-check --first-use-check
        "${DD_PROOF_BUNDLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/browser-reference.json"
        "${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/browser-reference.inputs.json")
endif()
