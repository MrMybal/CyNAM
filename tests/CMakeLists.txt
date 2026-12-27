add_executable(cynam_tests NetworkTests.cpp Allocations.cpp)
target_link_libraries(cynam_tests PRIVATE CyNAM::CyNAM)
target_compile_definitions(cynam_tests PRIVATE CYNAM_PROJECT_VERSION="${PROJECT_VERSION}")
cynam_warnings(cynam_tests)
add_executable(cynam_instrument_tests InstrumentTests.cpp Allocations.cpp)
target_link_libraries(cynam_instrument_tests PRIVATE CyNAM::CyNAM)
target_include_directories(cynam_instrument_tests PRIVATE ${PROJECT_SOURCE_DIR}/src)
find_package(Threads REQUIRED)
target_link_libraries(cynam_instrument_tests PRIVATE Threads::Threads)
cynam_warnings(cynam_instrument_tests)
# The network and the instruments of the repository, written by write_network.py and
# write_instrument.py.
add_test(NAME network_reference COMMAND cynam_tests ${CMAKE_CURRENT_SOURCE_DIR}/data/network)
add_test(NAME instrument_reference
    COMMAND cynam_instrument_tests ${CMAKE_CURRENT_SOURCE_DIR}/data/instrument)

# And those that Python writes now, when there is a Python with NumPy: the project's, or else any.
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

    set(cynam_fresh ${CMAKE_CURRENT_BINARY_DIR}/instrument)
    add_test(NAME python_writes_instrument COMMAND ${CYNAM_PYTHON} -B
        ${CMAKE_CURRENT_SOURCE_DIR}/write_instrument.py ${cynam_fresh} --seed 7)
    add_test(NAME instrument_from_python COMMAND cynam_instrument_tests ${cynam_fresh})
    set_tests_properties(python_writes_instrument PROPERTIES FIXTURES_SETUP cynam_instrument)
    set_tests_properties(instrument_from_python PROPERTIES FIXTURES_REQUIRED cynam_instrument)
    add_test(NAME python_files
        COMMAND ${CYNAM_PYTHON} -B ${CMAKE_CURRENT_SOURCE_DIR}/python_tests.py files
        ${CMAKE_CURRENT_BINARY_DIR}/names)

    # The training, on notes made up by the tests, when there is PyTorch. Then what it made, in C++.
    execute_process(COMMAND ${CYNAM_PYTHON} -B -c "import torch" RESULT_VARIABLE cynam_torch_missing
        OUTPUT_QUIET ERROR_QUIET)
    if(NOT cynam_torch_missing)
        set(cynam_fresh ${CMAKE_CURRENT_BINARY_DIR}/training)
        add_test(NAME python_training COMMAND ${CYNAM_PYTHON} -B
            ${CMAKE_CURRENT_SOURCE_DIR}/python_tests.py training ${cynam_fresh})
        add_test(NAME python_examples_only COMMAND ${CYNAM_PYTHON} -B
            ${CMAKE_CURRENT_SOURCE_DIR}/python_tests.py examples ${CMAKE_CURRENT_BINARY_DIR}/examples)
        add_test(NAME python_plays_trained COMMAND ${CYNAM_PYTHON} -B
            ${CMAKE_CURRENT_SOURCE_DIR}/write_instrument.py ${cynam_fresh}/played
            --model ${cynam_fresh}/held.cynam)
        add_test(NAME trained_from_python
            COMMAND cynam_instrument_tests ${cynam_fresh}/played sound)
        set_tests_properties(python_training PROPERTIES FIXTURES_SETUP cynam_training)
        set_tests_properties(python_plays_trained PROPERTIES FIXTURES_REQUIRED cynam_training
            FIXTURES_SETUP cynam_trained)
        set_tests_properties(trained_from_python PROPERTIES FIXTURES_REQUIRED cynam_trained)
    else()
        message(STATUS "CyNAM: no PyTorch; the tests of the training are left out")
    endif()
else()
    message(STATUS "CyNAM: no Python with NumPy; its tests are left out")
endif()
