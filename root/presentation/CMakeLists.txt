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

include(CTest)
if(BUILD_TESTING AND NOT EMSCRIPTEN AND CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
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
