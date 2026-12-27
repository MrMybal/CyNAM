add_executable(cynam_tests NetworkTests.cpp Allocations.cpp)
target_link_libraries(cynam_tests PRIVATE CyNAM::CyNAM)
target_compile_definitions(cynam_tests PRIVATE CYNAM_PROJECT_VERSION="${PROJECT_VERSION}")
cynam_warnings(cynam_tests)
# The network of the repository, written by write_network.py.
add_test(NAME network_reference COMMAND cynam_tests ${CMAKE_CURRENT_SOURCE_DIR}/data/network)

# And one that Python writes now, when there is a Python with NumPy: the project's, or else any.
find_program(CYNAM_PYTHON NAMES python3 python
    HINTS ${PROJECT_SOURCE_DIR}/.venv/Scripts ${PROJECT_SOURCE_DIR}/.venv/bin
    DOC "Python with NumPy, for the tests that go through it")
if(CYNAM_PYTHON)
    execute_process(COMMAND ${CYNAM_PYTHON} -B -c "import numpy" RESULT_VARIABLE cynam_numpy_missing
        OUTPUT_QUIET ERROR_QUIET)
endif()
if(CYNAM_PYTHON AND NOT cynam_numpy_missing)
    set(cynam_fresh ${CMAKE_CURRENT_BINARY_DIR}/network)
    add_test(NAME python_writes_network COMMAND ${CYNAM_PYTHON} -B
        ${CMAKE_CURRENT_SOURCE_DIR}/write_network.py ${cynam_fresh} --seed 7)
    add_test(NAME network_from_python COMMAND cynam_tests ${cynam_fresh})
    set_tests_properties(python_writes_network PROPERTIES FIXTURES_SETUP cynam_network)
    set_tests_properties(network_from_python PROPERTIES FIXTURES_REQUIRED cynam_network)
else()
    message(STATUS "CyNAM: no Python with NumPy; its tests are left out")
endif()
