"""Print the posts of one author from a Google Groups thread saved as text
(output of html2txt.py --full).

Usage: python -I gg_author_posts.py <author> <thread.txt> [<thread.txt> ...]
A post starts at a line equal to the author name that is followed within a
few lines by 'unread,' and ends at the next '{img:' profile-photo line.
Quoted lines (starting with '>') are dropped to keep only the author's text.
Standard library only.
"""
import sys


def posts(author, path):
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = [l.rstrip("\n") for l in f]
    out = []
    i = 0
    while i < len(lines):
        if lines[i].strip() == author and any(
                "unread," in l for l in lines[i + 1:i + 5]):
            j = i + 1
            date = ""
            for l in lines[i + 1:i + 6]:
                if "AM" in l or "PM" in l:
                    date = l.strip()
                    break
            body = []
            while j < len(lines) and not lines[j].startswith("{img:"):
                body.append(lines[j])
                j += 1
            out.append((date, body))
            i = j
        else:
            i += 1
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    author = sys.argv[1]
    for path in sys.argv[2:]:
        print(f"===== {path} =====")
        for date, body in posts(author, path):
            print(f"--- post dated: {date}")
            kept = [l for l in body if not l.lstrip().startswith(">")]
            text = "\n".join(kept)
            # trim the Google Groups boilerplate before the post text
            marker = "view the original message"
            k = text.find(marker)
            if k >= 0:
                text = text[k + len(marker):]
            print(text.strip())
            print()
