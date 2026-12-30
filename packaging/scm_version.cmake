# The build's version (notes/framework/framework_plan.md, Section 38.12), the same for the package, the engine and the
# gateway built alone, and the Android build:
#   SCM_BUILD_NUMBER  the build number, the number of commits of the history of the commit built
#                     (git rev-list --count HEAD), 0 when not known
#   SCM_COMMIT        that commit's hash, 8 hexadecimal digits, "" when not known
#   SCM_DIRTY         ON when the program's sources hold changes not committed (case B6; the list in scm_version)
#   SCM_VERSION       "N+H", "N+H.dirty" with changes, "unnumbered+H" or "unnumbered" when the number is not known
# Where the sources are no repository (an export, an archive of the sources) the builder gives the number and the
# commit, as CMake options (-DSCM_BUILD_NUMBER=1919 -DSCM_COMMIT=04e9c2c7) or as environment variables of the same names;
# otherwise git is asked, without its optional locks, so that a checkout's index is never written. A value given wins
# over git's. The version is found when the build folder is configured, as before.
function(scm_version source_dir)
    set(number "${SCM_BUILD_NUMBER}")
    set(commit "${SCM_COMMIT}")
    if(number STREQUAL "" AND DEFINED ENV{SCM_BUILD_NUMBER})
        set(number "$ENV{SCM_BUILD_NUMBER}")
    endif()
    if(commit STREQUAL "" AND DEFINED ENV{SCM_COMMIT})
        set(commit "$ENV{SCM_COMMIT}")
    endif()
    set(dirty OFF)
    find_package(Git QUIET)
    if(GIT_FOUND)
        if(number STREQUAL "")
            execute_process(COMMAND "${GIT_EXECUTABLE}" --no-optional-locks rev-list --count HEAD
                            WORKING_DIRECTORY "${source_dir}" OUTPUT_VARIABLE out RESULT_VARIABLE rc
                            OUTPUT_STRIP_TRAILING_WHITESPACE ERROR_QUIET)
            if(rc EQUAL 0)
                set(number "${out}")
            endif()
        endif()
        if(commit STREQUAL "")
            execute_process(COMMAND "${GIT_EXECUTABLE}" --no-optional-locks rev-parse --short=8 HEAD
                            WORKING_DIRECTORY "${source_dir}" OUTPUT_VARIABLE out RESULT_VARIABLE rc
                            OUTPUT_STRIP_TRAILING_WHITESPACE ERROR_QUIET)
            if(rc EQUAL 0)
                set(commit "${out}")
                # Changes not committed to the program's sources (Section 38.12, case B6), judged only where git gave
                # the commit, so that this is that checkout: the files the programs, the package and the APK are built
                # from, as pathspecs from the repository's root, this module's folder's parent. A change to the notes,
                # the checks or the documents at the root leaves the build unmarked, and so does a file git does not
                # track, as with git describe --dirty before. android/build_apk.sh tests the same list.
                get_filename_component(top "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/.." ABSOLUTE)
                execute_process(COMMAND "${GIT_EXECUTABLE}" --no-optional-locks status --porcelain --untracked-files=no
                                        -- CMakeLists.txt CMakePresets.json LICENSE licenses packaging engine
                                        ":(exclude)engine/checks" gateway ":(exclude)gateway/checks" launcher
                                        frontend/web frontend/examples android build_android.sh
                                WORKING_DIRECTORY "${top}" OUTPUT_VARIABLE out RESULT_VARIABLE rc
                                OUTPUT_STRIP_TRAILING_WHITESPACE ERROR_QUIET)
                if(rc EQUAL 0 AND NOT out STREQUAL "")
                    set(dirty ON)
                endif()
            endif()
        endif()
    endif()
    if(NOT number MATCHES "^[1-9][0-9]*$")
        set(number 0)
    endif()
    string(TOLOWER "${commit}" commit)
    if(commit MATCHES "^[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]")
        string(SUBSTRING "${commit}" 0 8 commit)
    else()
        set(commit "")
    endif()
    if(number GREATER 0)
        set(version "${number}")
    else()
        set(version "unnumbered")
    endif()
    if(NOT commit STREQUAL "")
        set(version "${version}+${commit}")
        if(dirty)
            set(version "${version}.dirty")
        endif()
    endif()
    set(SCM_BUILD_NUMBER "${number}" PARENT_SCOPE)
    set(SCM_COMMIT "${commit}" PARENT_SCOPE)
    set(SCM_DIRTY "${dirty}" PARENT_SCOPE)
    set(SCM_VERSION "${version}" PARENT_SCOPE)
endfunction()

# A Windows version resource for a program (Section 38.12, case B3), so that the file's Properties show the build: the
# number as the fourth part of the file and product versions (0.0.0.N; a part holds at most 65535, a larger number
# leaves it 0 and the texts still give it), the version text as the product version, and the program's description.
# Nothing on other systems.
function(scm_version_resource target description)
    if(NOT WIN32)
        return()
    endif()
    set(SCM_RC_BUILD "${SCM_BUILD_NUMBER}")
    if(SCM_RC_BUILD GREATER 65535)
        set(SCM_RC_BUILD 0)
    endif()
    set(SCM_RC_DESCRIPTION "${description}")
    get_target_property(name ${target} OUTPUT_NAME)
    if(NOT name)
        set(name "${target}")
    endif()
    get_target_property(type ${target} TYPE)
    if(type STREQUAL "SHARED_LIBRARY")  # the FFT library (engine/CMakeLists.txt, scmfft)
        set(SCM_RC_FILENAME "${name}.dll")
        set(SCM_RC_FILETYPE VFT_DLL)
    else()
        set(SCM_RC_FILENAME "${name}.exe")
        set(SCM_RC_FILETYPE VFT_APP)
    endif()
    set(SCM_RC_VERSION "${SCM_VERSION}")
    configure_file("${CMAKE_CURRENT_FUNCTION_LIST_DIR}/version.rc.in"
                   "${CMAKE_CURRENT_BINARY_DIR}/${target}_version.rc" @ONLY)
    target_sources(${target} PRIVATE "${CMAKE_CURRENT_BINARY_DIR}/${target}_version.rc")
endfunction()
