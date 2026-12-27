cmake_minimum_required(VERSION 3.25)
project(roaring_bitmap LANGUAGES CXX)

# Fail at configure time if the compiler lacks C++26; never fall back.
set(CMAKE_CXX_STANDARD 26)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

get_property(is_multi_config GLOBAL PROPERTY GENERATOR_IS_MULTI_CONFIG)
if(NOT is_multi_config AND NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Debug CACHE STRING "Build type" FORCE)
endif()
set_property(CACHE CMAKE_BUILD_TYPE PROPERTY STRINGS Debug Release RelWithDebInfo MinSizeRel)

add_library(roaring STATIC src/roaring_bitmap.cpp src/bitmap.cpp src/array_container.cpp src/adapting_container.cpp)
target_include_directories(roaring PUBLIC include)
target_compile_options(roaring PUBLIC
  $<$<CXX_COMPILER_ID:GNU,Clang,AppleClang>:-Wall -Wextra -Wpedantic -Wshadow -Wconversion -Wsign-conversion>
  $<$<CXX_COMPILER_ID:MSVC>:/W4 /permissive->)

# Test and benchmark executables are only created once their source is non-empty,
# so the empty starter files build cleanly. Editing them re-runs configure.
enable_testing()
function(add_optional_executable name source)
  set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${source})
  file(SIZE ${CMAKE_CURRENT_SOURCE_DIR}/${source} size)
  if(size GREATER 0)
    add_executable(${name} ${source})
    target_link_libraries(${name} PRIVATE roaring)
  else()
    message(STATUS "${source} is empty: skipping target ${name}")
  endif()
endfunction()

add_optional_executable(test_roaring tests/test_roaring.cpp)
if(TARGET test_roaring)
  add_test(NAME test_roaring COMMAND test_roaring)
endif()
add_optional_executable(benchmark benchmarks/benchmark.cpp)

add_executable(main main.cpp)
target_link_libraries(main PRIVATE roaring)