# SPDX-FileCopyrightText: 2026 NovelAI Image SDK contributors
# SPDX-License-Identifier: CC0-1.0

function(novelai_import_native library dll)
    if(TARGET novelai::c_native)
        return()
    endif()
    if(WIN32 AND dll)
        add_library(novelai::c_native SHARED IMPORTED GLOBAL)
        set_target_properties(novelai::c_native PROPERTIES
            IMPORTED_IMPLIB "${library}" IMPORTED_LOCATION "${dll}")
    else()
        add_library(novelai::c_native UNKNOWN IMPORTED GLOBAL)
        set_target_properties(novelai::c_native PROPERTIES IMPORTED_LOCATION "${library}")
    endif()
endfunction()

# The consumer owns its executable, so attach deployment to that target. Works
# with single- and multi-configuration generators; no global PATH changes.
function(novelai_deploy_runtime target)
    get_target_property(kind novelai::c_native TYPE)
    if(WIN32 AND kind STREQUAL "SHARED_LIBRARY")
        add_custom_command(TARGET "${target}" POST_BUILD
            COMMAND "${CMAKE_COMMAND}" -E copy_if_different
                "$<TARGET_FILE:novelai::c_native>" "$<TARGET_FILE_DIR:${target}>"
            VERBATIM)
    endif()
endfunction()
