cmake_minimum_required(VERSION 3.20)
project(SCOPE VERSION 1.1.0 LANGUAGES CXX)

include(CTest)

add_library(scope_core src/scheduler.cpp)
target_include_directories(scope_core PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/include)
target_compile_features(scope_core PUBLIC cxx_std_17)
set_target_properties(scope_core PROPERTIES CXX_EXTENSIONS OFF)

if(MSVC)
  target_compile_options(scope_core PRIVATE /W4 /permissive-)
else()
  target_compile_options(scope_core PRIVATE -Wall -Wextra -Wpedantic -Wconversion -Wshadow)
endif()

add_executable(scope-demo main.cpp)
target_link_libraries(scope-demo PRIVATE scope_core)

if(BUILD_TESTING)
  add_executable(scope-cpp-tests tests/cpp_scheduler_tests.cpp)
  target_link_libraries(scope-cpp-tests PRIVATE scope_core)
  add_test(NAME scope-cpp-tests COMMAND scope-cpp-tests)
endif()

install(TARGETS scope_core scope-demo)
install(DIRECTORY include/ DESTINATION include)
