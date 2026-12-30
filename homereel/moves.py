"""Fichiers renommés ou déplacés : on garde le même élément, donc la progression, les « vus » et les badges."""
import os


def stat_of(path):
    try:
        st = os.stat(path)
        return st.st_size, st.st_mtime
    except OSError:
        return None, None


def find_moves(lost, new):
    """Associe chaque élément disparu au nouveau fichier de même taille, et de même date ou de même nom.
    En cas de doute (plusieurs candidats), on n'associe rien plutôt que de se tromper."""
    by_size = {}
    for p in new:
        size, mtime = stat_of(p)
        if size:
            by_size.setdefault(size, []).append((p, mtime))
    name = lambda p: os.path.basename(p).lower()

    def candidates(row, same_name):
        return [p for p, m in by_size.get(row["size"], [])
                if (name(p) == name(row["path"]) if same_name else row["mtime"] is not None and abs(m - row["mtime"]) < 2.5)]
    out, left, used = [], list(lost), set()
    for same_name in (True, False):
        wanted = {}
        for r in left:
            for p in candidates(r, same_name):
                if p not in used:
                    wanted.setdefault(r["id"], []).append(p)
        claims = {}
        for ps in wanted.values():
            for p in ps:
                claims[p] = claims.get(p, 0) + 1
        for r in list(left):
            ps = wanted.get(r["id"], [])
            if len(ps) == 1 and claims[ps[0]] == 1:
                out.append((r, ps[0]))
                used.add(ps[0])
                left.remove(r)
    return out


def adopt(c, old, path, d):
    """L'élément `old` vit maintenant à `path`. Si le titre deviné change, sa fiche suit."""
    st = stat_of(path)
    key, was = d["key"], old["key"]
    if key != was:
        alone = not c.execute("SELECT 1 FROM items WHERE key=? AND id!=?", (was, old["id"])).fetchone()
        m = c.execute("SELECT * FROM meta WHERE key=?", (was,)).fetchone()
        exists = c.execute("SELECT 1 FROM meta WHERE key=?", (key,)).fetchone()
        if alone and m and m["locked"] and not exists and m["kind"] == d["kind"]:
            c.execute("UPDATE meta SET key=? WHERE key=?", (key, was))   # fiche corrigée à la main : elle est conservée
            c.execute("UPDATE episodes SET key=? WHERE key=?", (key, was))
        else:
            c.execute("INSERT OR IGNORE INTO meta(key,kind,title,year) VALUES(?,?,?,?)", (key, d["kind"], d["title"], d["year"]))
        if alone:
            for table in ("badge_items", "custom_art", "intros"):
                c.execute(f"UPDATE OR IGNORE {table} SET key=? WHERE key=?", (key, was))
            c.execute("UPDATE meta SET age_manual=COALESCE(age_manual, ?) WHERE key=?", (m["age_manual"] if m else None, key))
    c.execute("UPDATE items SET path=?, key=?, season=?, episode=?, size=?, mtime=? WHERE id=?",
              (path, key, d["season"], d["episode"], *st, old["id"]))
    c.execute("UPDATE OR REPLACE overrides SET path=? WHERE path=?", (path, old["path"]))
