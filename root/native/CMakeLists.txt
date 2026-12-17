cmake_minimum_required(VERSION 3.20)
project(dd_native_diagnostic LANGUAGES C CXX)

include(CTest)
set(MICROPYTHON_EMBED_DIR "${CMAKE_CURRENT_SOURCE_DIR}/out/generated/micropython_embed"
    CACHE PATH "Generated MicroPython embed package")
if(ANDROID AND DD_BUILD_GAME)
    if(ANDROID_ABI STREQUAL "arm64-v8a")
        set(DD_MP_TARGET android-arm64)
    elseif(ANDROID_ABI STREQUAL "x86_64")
        set(DD_MP_TARGET android-x64)
    else()
        message(FATAL_ERROR "Unsupported native game ABI: ${ANDROID_ABI}")
    endif()
    set(MICROPYTHON_EMBED_DIR "${CMAKE_CURRENT_SOURCE_DIR}/out/generated/${DD_MP_TARGET}/micropython_embed"
        CACHE PATH "Generated MicroPython embed package" FORCE)
endif()
set(MICROPYTHON_SOURCE "${CMAKE_CURRENT_SOURCE_DIR}/out/vendor/micropython"
    CACHE PATH "Pinned MicroPython source")
if(NOT EXISTS "${MICROPYTHON_EMBED_DIR}/genhdr/qstrdefs.generated.h")
    message(FATAL_ERROR "Generate the pinned MicroPython embed package first; see README.md")
endif()

file(GLOB MP_CORE CONFIGURE_DEPENDS "${MICROPYTHON_EMBED_DIR}/py/*.c")
add_library(dd_vm STATIC
    ${MP_CORE}
    "${MICROPYTHON_EMBED_DIR}/shared/runtime/gchelper_generic.c"
    "${MICROPYTHON_SOURCE}/extmod/modre.c"
    "${MICROPYTHON_SOURCE}/extmod/modrandom.c"
    "${MICROPYTHON_SOURCE}/extmod/modjson.c"
    runtime/dd_sha256.c
    runtime/dd_vm.c
    runtime/dd_platform.c
    runtime/dd_source_fs.c)
if(NOT ANDROID)
    target_sources(dd_vm PRIVATE "${MICROPYTHON_EMBED_DIR}/port/mphalport.c")
endif()
set_target_properties(dd_vm PROPERTIES POSITION_INDEPENDENT_CODE ON)
target_include_directories(dd_vm PUBLIC runtime PRIVATE
    "${MICROPYTHON_EMBED_DIR}" "${MICROPYTHON_EMBED_DIR}/port" "${MICROPYTHON_SOURCE}")
if(WIN32)
    target_include_directories(dd_vm PRIVATE runtime/win_compat)
    target_compile_definitions(dd_vm PRIVATE _CRT_SECURE_NO_WARNINGS)
    target_link_libraries(dd_vm PUBLIC bcrypt)
endif()

option(DD_BUILD_GAME "Build the SDL3 native game client" OFF)
option(DD_BUILD_GAME_TESTS "Build native client qualification tools" OFF)
set(DD_VENDOR_DIR "${CMAKE_CURRENT_SOURCE_DIR}/out/vendor" CACHE PATH "Pinned native dependencies")
if(DD_BUILD_GAME)
    if(NOT EXISTS "${DD_VENDOR_DIR}/SDL3-3.4.22/CMakeLists.txt" OR
       NOT EXISTS "${DD_VENDOR_DIR}/json.hpp" OR NOT EXISTS "${DD_VENDOR_DIR}/stb_truetype.h")
        message(FATAL_ERROR "Run the SDL3 and presentation dependency bootstraps first")
    endif()
    set(SDL_TESTS OFF CACHE BOOL "" FORCE)
    set(SDL_EXAMPLES OFF CACHE BOOL "" FORCE)
    set(SDL_TEST_LIBRARY OFF CACHE BOOL "" FORCE)
    set(SDL_INSTALL OFF CACHE BOOL "" FORCE)
    # Older supported clang-cl versions cannot consume SDL's generated PCH.
    set(CMAKE_DISABLE_PRECOMPILE_HEADERS ON)
    if(ANDROID)
        set(SDL_SHARED ON CACHE BOOL "" FORCE)
        set(SDL_STATIC OFF CACHE BOOL "" FORCE)
    else()
        set(SDL_SHARED OFF CACHE BOOL "" FORCE)
        set(SDL_STATIC ON CACHE BOOL "" FORCE)
    endif()
    add_subdirectory("${DD_VENDOR_DIR}/SDL3-3.4.22" "${CMAKE_BINARY_DIR}/sdl3" EXCLUDE_FROM_ALL)
    if(WIN32 AND CMAKE_C_COMPILER_ID STREQUAL "Clang" AND TARGET SDL3-static)
        target_compile_options(SDL3-static PRIVATE $<$<COMPILE_LANGUAGE:C>:-Wno-documentation-unknown-command>)
    endif()
    set(DD_GAME_SOURCES presentation/game_main.cpp presentation/game_client.cpp
        presentation/scene_renderer.cpp presentation/text_renderer.cpp)
    if(ANDROID)
        add_library(main SHARED ${DD_GAME_SOURCES} presentation/android_output.c)
        set(DD_GAME_TARGET main)
    else()
        add_executable(DungeonDrifters ${DD_GAME_SOURCES})
        set(DD_GAME_TARGET DungeonDrifters)
    endif()
    target_compile_features(${DD_GAME_TARGET} PRIVATE cxx_std_17)
    target_include_directories(${DD_GAME_TARGET} PRIVATE "${DD_VENDOR_DIR}" presentation)
    target_link_libraries(${DD_GAME_TARGET} PRIVATE dd_vm SDL3::SDL3)
    if(ANDROID)
        target_link_libraries(${DD_GAME_TARGET} PRIVATE log android)
    endif()
endif()
if(DD_BUILD_GAME_TESTS AND NOT ANDROID)
    add_executable(dd-native-game-check tests_game/portable_main.c)
    target_link_libraries(dd-native-game-check PRIVATE dd_vm)
    if(DD_BUILD_GAME)
        add_executable(dd-native-game-smoke ${DD_GAME_SOURCES})
        target_compile_features(dd-native-game-smoke PRIVATE cxx_std_17)
        target_compile_definitions(dd-native-game-smoke PRIVATE DD_GAME_SMOKE=1)
        target_include_directories(dd-native-game-smoke PRIVATE "${DD_VENDOR_DIR}" presentation)
        target_link_libraries(dd-native-game-smoke PRIVATE dd_vm SDL3::SDL3)
    endif()
endif()

if(ANDROID)
    add_library(dd_native_android SHARED platform/android/jni/diagnostic.cpp
        platform/android/jni/output.c)
    target_link_libraries(dd_native_android PRIVATE dd_vm m)
endif()
target_compile_features(dd_vm PRIVATE c_std_99)

if(WIN32)
    add_executable(dd-native-diagnostic platform/windows/main.cpp)
    target_link_libraries(dd-native-diagnostic PRIVATE dd_vm)
    add_test(NAME vm_lifecycle COMMAND dd-native-diagnostic "${CMAKE_CURRENT_SOURCE_DIR}")
    set_tests_properties(vm_lifecycle PROPERTIES TIMEOUT 20)
    add_test(NAME missing_module COMMAND dd-native-diagnostic "${CMAKE_CURRENT_SOURCE_DIR}"
        "import _dd_missing_required_module")
    set_tests_properties(missing_module PROPERTIES WILL_FAIL TRUE TIMEOUT 20)
    add_test(NAME vm_memory_error COMMAND dd-native-diagnostic "${CMAKE_CURRENT_SOURCE_DIR}" --oom)
    set_tests_properties(vm_memory_error PROPERTIES TIMEOUT 20)
endif()
