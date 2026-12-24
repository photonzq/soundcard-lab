// The instance of the program that this gateway serves (framework_plan.md, Section 148; interfaces.md, Section 3):
// which engine's directory mapping it attaches to, and which subfolders of the data folder its lock-in history and
// Meters log write. 1 unless --instance sets another; the launcher sets it for every instance from 2 on.
#pragma once

#include <string>

void gw_set_instance(unsigned instance);
unsigned gw_instance();

// The engine's directory mapping of an instance, named as engine_dir_name_for in engine/src/engine_dir.cpp names it:
// Local\scm-engine on Windows and /scm-<uid>-engine on Linux for instance 1, with "-<k>" added from instance 2 on.
std::string gw_directory_name(unsigned instance);

// A folder of the data folder that instances keep apart (Section 148.7, case 3a): `folder` itself for instance 1, its
// subfolder named by the instance's number from instance 2 on. The lock-in history and the Meters log remove every
// segment file in their folder when they first write there, so a shared folder would lose another instance's files.
std::string gw_instance_folder(const std::string& folder);
