"""Plan Section 38.12 as the user chose its cases (B1 (b), B2 (a), B3, B4 (a), and B5): one build number and commit for
the package, the engine and the gateway built alone, and the Android app, 0.1.0 dropped; Windows version resources; the
gateway's state message carrying its build; a line in the Settings dialog naming it. packaging/scm_version.cmake and
packaging/version.rc.in are new files written beside this script's run; this script edits the files that use them.
Exact replacements found once; the files keep their line ends.

    python edit_build_number.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])

TOP = [
    ("project(soundcardlab VERSION 0.1.0 LANGUAGES C CXX)", "project(soundcardlab LANGUAGES C CXX)"),
    ("""set(SCM_VERSION "${PROJECT_VERSION}")
find_package(Git QUIET)
if(GIT_FOUND)
    execute_process(COMMAND "${GIT_EXECUTABLE}" describe --always --dirty --abbrev=7
                    WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}" OUTPUT_VARIABLE scm_describe
                    OUTPUT_STRIP_TRAILING_WHITESPACE RESULT_VARIABLE scm_describe_result ERROR_QUIET)
    if(scm_describe_result EQUAL 0 AND scm_describe)
        set(SCM_VERSION "${PROJECT_VERSION}+${scm_describe}")
    endif()
endif()
message(STATUS "Package version ${SCM_VERSION}")""",
     """# The build number and the commit, "1919+04e9c2c7" (packaging/scm_version.cmake; framework_plan.md, Section 38.12):
# given as -DSCM_BUILD_NUMBER and -DSCM_COMMIT, or the environment variables of those names, where the sources are no
# repository, else from git. The engine, the gateway and the launcher take the same.
include(packaging/scm_version.cmake)
scm_version("${CMAKE_CURRENT_SOURCE_DIR}")
message(STATUS "Package version ${SCM_VERSION}")"""),
    ("""set(CPACK_PACKAGE_VERSION "${PROJECT_VERSION}")""",
     """set(CPACK_PACKAGE_VERSION "${SCM_BUILD_NUMBER}")  # the build number; the archive's name carries the whole version"""),
]

ENGINE = [
    ("""project(soundcard_engine LANGUAGES C CXX)
""",
     """project(soundcard_engine LANGUAGES C CXX)

# The build's version (../packaging/scm_version.cmake; framework_plan.md, Section 38.12), for the engine's Windows
# version resource: the package's when built as part of it, else found here.
if(NOT DEFINED SCM_VERSION)
    include("${CMAKE_CURRENT_SOURCE_DIR}/../packaging/scm_version.cmake")
    scm_version("${CMAKE_CURRENT_SOURCE_DIR}")
endif()
"""),
    ("""    add_executable(engine apps/engine_main.cpp)
    target_link_libraries(engine PRIVATE engine_win)""",
     """    add_executable(engine apps/engine_main.cpp)
    target_link_libraries(engine PRIVATE engine_win)
    scm_version_resource(engine "soundcardlab engine")"""),
]

GATEWAY = [
    ("""# The program's version, written into the files the gateway makes (a preset's "program"; framework_plan.md, Section
# 86.14): the package's own (SCM_VERSION of the top-level CMakeLists.txt) when built as part of it, else "dev" with
# the commit it was built from. git is asked without its optional locks, so that a checkout's index is never written.
if(NOT DEFINED SCM_VERSION)
    set(SCM_VERSION "dev")
    find_package(Git QUIET)
    if(GIT_FOUND)
        execute_process(COMMAND "${GIT_EXECUTABLE}" --no-optional-locks describe --always --dirty --abbrev=7
                        WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}" OUTPUT_VARIABLE gw_describe
                        OUTPUT_STRIP_TRAILING_WHITESPACE RESULT_VARIABLE gw_describe_result ERROR_QUIET)
        if(gw_describe_result EQUAL 0 AND gw_describe)
            set(SCM_VERSION "dev+${gw_describe}")
        endif()
    endif()
endif()
target_compile_definitions(gateway_lib PUBLIC SCM_PROGRAM_VERSION="${SCM_VERSION}")""",
     """# The program's version (../packaging/scm_version.cmake; framework_plan.md, Sections 38.12 and 86.14), written into the
# files the gateway makes (a preset's "program") and sent to the pages in the state message (its "program"): the
# package's when built as part of it, else found here, from the builder's SCM_BUILD_NUMBER and SCM_COMMIT or from git
# (asked without its optional locks, so that a checkout's index is never written).
if(NOT DEFINED SCM_VERSION)
    include("${CMAKE_CURRENT_SOURCE_DIR}/../packaging/scm_version.cmake")
    scm_version("${CMAKE_CURRENT_SOURCE_DIR}")
endif()
if(SCM_DIRTY)
    set(scm_dirty 1)
else()
    set(scm_dirty 0)
endif()
target_compile_definitions(gateway_lib PUBLIC SCM_PROGRAM_VERSION="${SCM_VERSION}"
                           SCM_PROGRAM_BUILD=${SCM_BUILD_NUMBER} SCM_PROGRAM_COMMIT="${SCM_COMMIT}"
                           SCM_PROGRAM_DIRTY=${scm_dirty})"""),
    ("""add_executable(gateway src/main.cpp)
target_link_libraries(gateway PRIVATE gateway_lib)
""",
     """add_executable(gateway src/main.cpp)
target_link_libraries(gateway PRIVATE gateway_lib)
scm_version_resource(gateway "soundcardlab gateway")
"""),
    ("""add_executable(recorder recorder/recorder_main.cpp)
target_link_libraries(recorder PRIVATE gateway_lib)
""",
     """add_executable(recorder recorder/recorder_main.cpp)
target_link_libraries(recorder PRIVATE gateway_lib)
scm_version_resource(recorder "soundcardlab recorder")
"""),
]

LAUNCHER = [
    ("""target_compile_definitions(launcher PRIVATE SCM_VERSION="${SCM_VERSION}")""",
     """target_compile_definitions(launcher PRIVATE SCM_VERSION="${SCM_VERSION}")
scm_version_resource(launcher "soundcardlab")  # the version shown in the file's Properties (plan Section 38.12)"""),
]

CORE = [
    ("""    jset_str(d, m, "status", G->status);
    jset_str(d, m, "level", G->level);
    jset_str(d, m, "status_detail", G->status_detail);""",
     """    // the program's build (framework_plan.md, Section 38.12; interfaces.md, Section 8.3): its build number, 0 when
    // not known, its commit, "" when not known, whether its sources held changes, and its version text
    yyjson_mut_val* program = yyjson_mut_obj(d);
    jset_int(d, program, "build", SCM_PROGRAM_BUILD);
    jset_str(d, program, "commit", SCM_PROGRAM_COMMIT);
    jset_bool(d, program, "dirty", SCM_PROGRAM_DIRTY != 0);
    jset_str(d, program, "version", SCM_PROGRAM_VERSION);
    jset_val(d, m, "program", program);
    jset_str(d, m, "status", G->status);
    jset_str(d, m, "level", G->level);
    jset_str(d, m, "status_detail", G->status_detail);"""),
]

SETTINGS = [
    ("""            '<p class="small"><a id="hdr-licences" href="/static/licenses/index.html" target="_blank" ' +
            'rel="noopener">Licences</a></p>' +""",
     """            '<p class="small"><a id="hdr-licences" href="/static/licenses/index.html" target="_blank" ' +
            'rel="noopener">Licences</a><span id="hdr-version"></span></p>' +"""),
    ("""    function showState(m) {
        if (!dlg) return;""",
     """    // The program's build, after the Licences link (framework_plan.md, Section 38.12): "soundcardlab build 1919
    // (04e9c2c7)", ", changed sources" for a build from sources not committed, ", an unnumbered build" without a number.
    function versionText(p) {
        if (!p || typeof p !== "object") return "";
        const commit = p.commit ? ` (${p.commit}${p.dirty ? ", changed sources" : ""})` : "";
        return " · soundcardlab" + (p.build > 0 ? ` build ${p.build}` : ", an unnumbered build") + commit;
    }
    function showState(m) {
        if (!dlg) return;
        put($("hdr-version"), "textContent", versionText(m.program));"""),
]

APK = [
    ("""# --version-code is the number by which Android orders two builds, installing an update only over a lower one: by
# default the number of commits of the tree's history (git rev-list --count HEAD), which every commit raises, for every
# build, since a trial build and a release share key and application id; a tree that is no repository needs it given
# for a release, and a trial build there takes 1.""",
     """# --version-code is the number by which Android orders two builds, installing an update only over a lower one: by
# default the build number (framework_plan.md, Section 38.12), the environment's SCM_BUILD_NUMBER where it is set, else
# the number of commits of the tree's history (git rev-list --count HEAD), which every commit raises, for every build,
# since a trial build and a release share key and application id; a tree that is no repository needs it given (or
# SCM_BUILD_NUMBER) for a release, and a trial build there takes 1. The build number and the commit (SCM_COMMIT, else
# git's) go to build_android.sh in the environment, so that the gateway inside names the same build on the pages."""),
    ("""# --out is the APK's path, by default DIR/soundcard-app-build/soundcardlab.apk. --version-name is the version the app
# shows: by default the tree's git commit (with "-modified" when the tree differs from it), or the source stamp where
# the tree is no repository.""",
     """# --out is the APK's path, by default DIR/soundcard-app-build/soundcardlab.apk. --version-name is the version the app
# shows: by default the build's version as the packages name it, the build number and the commit, "1919+04e9c2c7"
# (".dirty" after it for sources not committed), or "src-" and the source stamp where neither is known."""),
    ("""if [ "$build_first" = 1 ]; then
    echo "== the programs' libraries (build_android.sh)\"""",
     """# ---- the build number and the commit (framework_plan.md, Section 38.12) ----------------------------------------------
# --version-code, else SCM_BUILD_NUMBER, else git's count; SCM_COMMIT, else git's hash with ".dirty" for changes not
# committed to the program's sources (case B6: the list packaging/scm_version.cmake tests; not the notes, the checks,
# the documents at the root or files git does not track). Exported for build_android.sh.
number=${version_code:-${SCM_BUILD_NUMBER:-}}
[ -n "$number" ] || number=$(git -C "$root" rev-list --count HEAD 2>/dev/null || true)
commit=${SCM_COMMIT:-}
dirty=""
if [ -z "$commit" ]; then
    commit=$(git -C "$root" rev-parse --short=8 HEAD 2>/dev/null || true)
    [ -z "$commit" ] || [ -z "$(git -C "$root" --no-optional-locks status --porcelain --untracked-files=no -- \\
        CMakeLists.txt CMakePresets.json LICENSE licenses packaging engine ':(exclude)engine/checks' gateway \\
        ':(exclude)gateway/checks' launcher frontend/web frontend/examples android build_android.sh 2>/dev/null)" ] ||
        dirty=.dirty
fi
commit=$(printf '%s' "$commit" | cut -c1-8)
[ -z "$number" ] || export SCM_BUILD_NUMBER="$number"
[ -z "$commit" ] || export SCM_COMMIT="$commit"

if [ "$build_first" = 1 ]; then
    echo "== the programs' libraries (build_android.sh)\""""),
    ("""if [ -z "$version_name" ]; then
    commit=$(git -C "$root" rev-parse --short=10 HEAD 2>/dev/null || true)
    if [ -n "$commit" ]; then
        version_name=$commit
        [ -z "$(git -C "$root" status --porcelain -- engine gateway android frontend packaging 2>/dev/null)" ] ||
            version_name=$commit-modified
    else
        version_name=src-$stamp
    fi
fi""",
     """if [ -z "$version_name" ]; then
    if [ -n "$number" ] && [ -n "$commit" ]; then
        version_name=$number+$commit$dirty
    elif [ -n "$commit" ]; then
        version_name=unnumbered+$commit$dirty
    else
        version_name=src-$stamp
    fi
fi"""),
    ("""if [ -z "$version_code" ]; then
    version_code=$(git -C "$root" rev-list --count HEAD 2>/dev/null || true)
    if [ -z "$version_code" ]; then""",
     """if [ -z "$version_code" ]; then
    version_code=$number
    if [ -z "$version_code" ]; then"""),
]


def apply(path, edits):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{path.name}: found {n} times: {old[:70]!r}")
        s = s.replace(old, new)
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", path)


apply(ROOT / "CMakeLists.txt", TOP)
apply(ROOT / "engine" / "CMakeLists.txt", ENGINE)
apply(ROOT / "gateway" / "CMakeLists.txt", GATEWAY)
apply(ROOT / "launcher" / "CMakeLists.txt", LAUNCHER)
apply(ROOT / "gateway" / "src" / "gw_core.cpp", CORE)
apply(ROOT / "frontend" / "web" / "settings.js", SETTINGS)
apply(ROOT / "android" / "build_apk.sh", APK)
