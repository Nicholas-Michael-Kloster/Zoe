cmake_minimum_required(VERSION 3.16)
project(zoe_am1_vessel LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_executable(test_am1_vessel test_am1_vessel.cpp)
target_compile_options(test_am1_vessel PRIVATE -Wall -Wextra -Werror -O2)

enable_testing()
add_test(NAME am1_listen_only_and_constitutional COMMAND test_am1_vessel listen_only)
add_test(NAME am1_100hz_sync_budget             COMMAND test_am1_vessel sync_ok)
add_test(NAME am1_sync_jitter_violation         COMMAND test_am1_vessel sync_jitter)
add_test(NAME am1_dual_channel_estop            COMMAND test_am1_vessel dual_estop)
