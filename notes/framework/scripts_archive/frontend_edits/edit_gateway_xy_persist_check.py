r"""gateway/checks/main_check.cpp: the X-Y picture's command 49 for its settings (framework_plan.md, Section 76.7):
on, with the size, the two inputs as x + 256 y, both ranges, the length in seconds and the tag; infinite; off; a size
below 16. The anchor must occur exactly once. Argument: the repository root.

    python edit_gateway_xy_persist_check.py <repository root>"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "gateway" / "checks" / "main_check.cpp"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
anchor = """        struct VecCase {
            bool vector, triggered;"""
new = """        // The X-Y picture's command 49 (interfaces.md, Section 33.5): input 2 along x and input 1 along y, 400 x 300
        // pixels, x over -0.5 .. 0.5 FS and y over -0.25 .. 0.25 FS, a length of 2 s, tag 5.
        {
            yyjson_mut_val* xy = yyjson_mut_obj(d);
            jset_bool(d, xy, "on", true);
            jset_str(d, xy, "length_by", "seconds");
            jset_num(d, xy, "length", 2.0);
            jset_int(d, xy, "width", 400);
            jset_int(d, xy, "height", 300);
            jset_int(d, xy, "x", 1);
            jset_int(d, xy, "y", 0);
            jset_num(d, xy, "x_lo", -0.5);
            jset_num(d, xy, "x_hi", 0.5);
            jset_num(d, xy, "y_lo", -0.25);
            jset_num(d, xy, "y_hi", 0.25);
            MainCmd c = main_xy_persist_command(xy, 5.0);
            check_int("X-Y picture: code 49", c.code, CMD_XY_PERSIST_SET);
            check_int("X-Y picture: iargs[0], the width", c.iargs.size() > 0 ? c.iargs[0] : -1, 400);
            check_int("X-Y picture: iargs[1], the height", c.iargs.size() > 1 ? c.iargs[1] : -1, 300);
            check_int("X-Y picture: iargs[2], on", c.iargs.size() > 2 ? c.iargs[2] : -1, 1);
            check_int("X-Y picture: iargs[3], x + 256 y (input 2 along x, input 1 along y)",
                      c.iargs.size() > 3 ? c.iargs[3] : -1, 1);
            check_num("X-Y picture: args[0], the length (s)", c.args.size() > 0 ? c.args[0] : -1, 2.0, 0);
            check_num("X-Y picture: args[2] and [3], x's range (sum of |lo| and hi)",
                      c.args.size() > 3 ? -c.args[2] + c.args[3] : -1, 1.0, 0);
            check_num("X-Y picture: args[4], the tag", c.args.size() > 4 ? c.args[4] : -1, 5.0, 0);
            check_num("X-Y picture: args[5] and [6], y's range (lo)", c.args.size() > 5 ? c.args[5] : 0, -0.25, 0);
            check_num("X-Y picture: args[6], y's range (hi)", c.args.size() > 6 ? c.args[6] : 0, 0.25, 0);
            jset_str(d, xy, "length_by", "infinite");
            check_num("X-Y picture, infinite: args[0], length 0", main_xy_persist_command(xy, 6.0).args[0], 0.0, 0);
            jset_bool(d, xy, "on", false);
            check_int("X-Y picture off: iargs[2] 0", main_xy_persist_command(xy, 7.0).iargs[2], 0);
            jset_bool(d, xy, "on", true);
            jset_int(d, xy, "height", 8);
            check_int("X-Y picture of 8 rows: off (iargs[2] 0)", main_xy_persist_command(xy, 8.0).iargs[2], 0);
        }
        struct VecCase {
            bool vector, triggered;"""
assert s.count(anchor) == 1
s = s.replace(anchor, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print(f"patched {p}")
