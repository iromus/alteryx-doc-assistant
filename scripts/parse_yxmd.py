#!/usr/bin/env python3
"""Alteryx ワークフロー(.yxmd)を読み取り、構造を JSON で出力する。

使い方:  python -I scripts/parse_yxmd.py <file.yxmd>

Python 3 の標準ライブラリだけで動く。ワークフローは変更しない(読み取り専用)。
出力する内容:
  - tools:        ツールID、プラグイン名、注釈名、設定の要点、つながり
  - connections:  ツールどうしの接続
  - order:        上流から下流への処理順(トポロジカル順)
  - hints:        機械的に見つけた「気になる点」の候補(判断はスキル側で行う)
設定を読み取れないツールは config_read=false とし、中身を推測しない。
"""
import json
import re
import sys
import xml.etree.ElementTree as ET

INPUT_TOOLS = {"DbFileInput", "TextInput", "DynamicInput", "MapInput"}
OUTPUT_TOOLS = {"DbFileOutput", "Browse", "BrowseV2", "Layout", "Render", "ReportRenderer"}
NON_FLOW_TOOLS = {"TextBox", "ToolContainer", "Comment", "Explorer", "Annotation"}
# 設定の要点を読み取れるツール
KNOWN_TOOLS = {
    "DbFileInput", "DbFileOutput", "TextInput", "Filter", "Formula", "Select",
    "Summarize", "Join", "Sort", "Unique", "Union", "Browse", "BrowseV2",
    "Sample",
}

ABS_PATH_RE = re.compile(r"^(?:[A-Za-z]:[\\/]|\\\\|/(?:home|Users|mnt|var|srv|opt)/)")
USER_PATH_RE = re.compile(r"(?:[A-Za-z]:[\\/]Users[\\/]|/home/|/Users/)", re.I)
CRED_RE = re.compile(r"(?:^|[;\s])(?:pwd|password|passwd|uid|user id|username)\s*=\s*[^;\s]+", re.I)
PWD_RE = re.compile(r"(?:^|[;\s])(?:pwd|password|passwd)\s*=\s*[^;\s]+", re.I)


def short_plugin(plugin):
    """'AlteryxBasePluginsGui.Filter.Filter' -> 'Filter'"""
    if not plugin:
        return ""
    name = plugin.split(".")[-1]
    return {"AlteryxSelect": "Select"}.get(name, name)


def text(el):
    return (el.text or "").strip() if el is not None else ""


def split_file_value(value):
    """'path|||sheet' を (path, sub) に分ける。"""
    if "|||" in value:
        p, s = value.split("|||", 1)
        return p, s
    return value, ""


def classify_source(path):
    low = path.lower()
    if low.startswith("odbc:") or low.startswith("oledb:"):
        return "database-connection"
    if low.startswith("aka:"):
        return "alias"
    if re.match(r"^[a-z]+:", low) and not re.match(r"^[a-z]:[\\/]", low):
        return "other-scheme"
    if path.startswith("\\\\"):
        return "unc"
    if ABS_PATH_RE.match(path):
        return "absolute-path"
    return "relative-path"


def read_config(short, cfg):
    """ツールごとの設定の要点を辞書で返す。"""
    c = {}
    if cfg is None:
        return c
    if short in ("DbFileInput", "DbFileOutput"):
        f = cfg.find("File")
        raw = text(f)
        path, sub = split_file_value(raw)
        c["file"] = path
        if sub:
            c["sub"] = sub  # シート名またはクエリ
        c["source_kind"] = classify_source(path) if path else "empty"
        if f is not None and f.get("FileFormat"):
            c["file_format_code"] = f.get("FileFormat")
        opt = cfg.find("FormatSpecificOptions")
        if opt is not None:
            for ch in opt:
                if text(ch):
                    c[ch.tag] = text(ch)
        for tag in ("HeaderRow", "FirstRowData", "RecordLimit"):
            n = cfg.find(tag)
            if n is not None and text(n):
                c[tag] = text(n)
    elif short == "TextInput":
        fields = [f.get("name") for f in cfg.findall("./Fields/Field")]
        rows = cfg.findall("./Data/r")
        c["fields"] = fields
        c["row_count"] = len(rows)
    elif short == "Filter":
        mode = text(cfg.find("Mode"))
        c["mode"] = mode
        expr = cfg.find("Expression")
        c["expression"] = text(expr)
        simple = cfg.find("Simple")
        if simple is not None:
            c["simple"] = {ch.tag: text(ch) for ch in simple}
    elif short == "Formula":
        c["formulas"] = [
            {"field": ff.get("field"), "expression": ff.get("expression"), "type": ff.get("type")}
            for ff in cfg.findall("./FormulaFields/FormulaField")
        ]
    elif short == "Select":
        fields = cfg.findall("./SelectFields/SelectField")
        sel = []
        for f in fields:
            name = f.get("field")
            if name == "*Unknown":
                c["unknown_fields"] = "selected" if f.get("selected") == "True" else "deselected"
                continue
            sel.append({
                "field": name,
                "selected": f.get("selected") == "True",
                **({"rename": f.get("rename")} if f.get("rename") and f.get("rename") != name else {}),
                **({"type": f.get("type")} if f.get("type") else {}),
            })
        c["fields"] = sel
    elif short == "Summarize":
        c["fields"] = [
            {"field": f.get("field"), "action": f.get("action"),
             **({"rename": f.get("rename")} if f.get("rename") else {})}
            for f in cfg.findall("./SummarizeFields/SummarizeField")
        ]
    elif short == "Join":
        c["by_record_position"] = (cfg.find("JoinByRecordPos").get("value") == "True"
                                   if cfg.find("JoinByRecordPos") is not None else False)
        for info in cfg.findall("JoinInfo"):
            side = info.get("connection")
            c["join_" + (side or "").lower()] = [f.get("field") for f in info.findall("Field")]
    elif short == "Sort":
        c["fields"] = [{"field": f.get("field"), "order": f.get("order")}
                       for f in cfg.findall("./SortInfo/Field")]
    elif short == "Unique":
        c["fields"] = [f.get("field") for f in cfg.findall("./UniqueFields/Field")]
    elif short == "Union":
        mode = cfg.find("Mode")
        c["mode"] = text(mode)
    elif short == "Sample":
        for tag in ("Mode", "N", "GroupFields"):
            n = cfg.find(tag)
            if n is not None:
                c[tag] = text(n) or n.attrib
    else:
        # 未対応のツール: 中身を解釈せず、見えている平らな値だけを渡す(推測しない)
        flat = {}
        for ch in cfg:
            v = text(ch) or (dict(ch.attrib) if ch.attrib else "")
            if v:
                flat[ch.tag] = v
            if len(flat) >= 8:
                break
        if flat:
            c["raw_preview"] = flat
    return c


def collect_nodes(parent, container_id, out):
    for node in parent.findall("Node"):
        out.append((node, container_id))
        tid = node.get("ToolID")
        child = node.find("ChildNodes")
        if child is not None:
            collect_nodes(child, tid, out)


def parse(path):
    tree = ET.parse(path)
    root = tree.getroot()
    if root.tag != "AlteryxDocument":
        raise ValueError("AlteryxDocument ではありません(.yxmd ではない可能性)")

    nodes_el = root.find("Nodes")
    raw_nodes = []
    if nodes_el is not None:
        collect_nodes(nodes_el, None, raw_nodes)

    tools = {}
    for node, container_id in raw_nodes:
        tid = node.get("ToolID")
        gui = node.find("GuiSettings")
        plugin = gui.get("Plugin") if gui is not None else ""
        short = short_plugin(plugin)
        pos = gui.find("Position") if gui is not None else None
        props = node.find("Properties")
        cfg = props.find("Configuration") if props is not None else None
        ann = props.find("Annotation") if props is not None else None
        name = text(ann.find("Name")) if ann is not None else ""
        default_ann = text(ann.find("DefaultAnnotationText")) if ann is not None else ""
        eng = node.find("EngineSettings")
        macro = eng.get("Macro") if eng is not None else None
        entry = {
            "id": tid,
            "plugin": plugin,
            "tool": short or ("Macro" if macro else "?"),
            "name": name,
            "annotation_text": default_ann,
            "position": ({"x": pos.get("x"), "y": pos.get("y")} if pos is not None else None),
            "container": container_id,
            "config_read": short in KNOWN_TOOLS and cfg is not None,
            "config": read_config(short, cfg) if short else {},
            "inputs": [],
            "outputs": [],
        }
        if macro:
            entry["macro"] = macro
            entry["config_read"] = False
        if short == "ToolContainer" and cfg is not None:
            cap = cfg.find("Caption")
            entry["config"] = {"caption": text(cap)}
            dis = cfg.find("Disabled")
            if dis is not None:
                entry["config"]["disabled"] = dis.get("value") == "True"
            entry["config_read"] = True
        if short == "TextBox" and cfg is not None:
            entry["config"] = {"text": text(cfg.find("Text"))}
            entry["config_read"] = True
        tools[tid] = entry

    connections = []
    conns_el = root.find("Connections")
    if conns_el is not None:
        for cn in conns_el.findall("Connection"):
            o, d = cn.find("Origin"), cn.find("Destination")
            if o is None or d is None:
                continue
            c = {
                "from": o.get("ToolID"), "from_anchor": o.get("Connection"),
                "to": d.get("ToolID"), "to_anchor": d.get("Connection"),
            }
            connections.append(c)
            if c["from"] in tools:
                tools[c["from"]]["outputs"].append({"anchor": c["from_anchor"], "to": c["to"], "to_anchor": c["to_anchor"]})
            if c["to"] in tools:
                tools[c["to"]]["inputs"].append({"anchor": c["to_anchor"], "from": c["from"], "from_anchor": c["from_anchor"]})

    order = topo_order(tools, connections)
    hints = find_hints(tools)
    meta = {"yxmdVer": root.get("yxmdVer"), "tool_count": len(tools)}
    return {"file": path, "meta": meta, "order": order, "tools": list(tools.values()),
            "connections": connections, "hints": hints}


def topo_order(tools, connections):
    indeg = {t: 0 for t in tools}
    adj = {t: [] for t in tools}
    for c in connections:
        if c["from"] in tools and c["to"] in tools:
            adj[c["from"]].append(c["to"])
            indeg[c["to"]] += 1
    ready = sorted((t for t, n in indeg.items() if n == 0), key=lambda x: int(x) if x.isdigit() else 0)
    out = []
    while ready:
        t = ready.pop(0)
        out.append(t)
        for nx in adj[t]:
            indeg[nx] -= 1
            if indeg[nx] == 0:
                ready.append(nx)
    rest = [t for t in tools if t not in out]  # 循環など
    return out + rest


def label(t):
    nm = f"「{t['name']}」" if t["name"] else ""
    return f"ツールID {t['id']}({t['tool']}){nm}"


def find_hints(tools):
    h = []

    def add(sev, kind, ids, msg, evidence=None):
        d = {"severity": sev, "kind": kind, "tool_ids": ids, "message": msg}
        if evidence:
            d["evidence"] = evidence
        h.append(d)

    for t in tools.values():
        s = t["tool"]
        if s in NON_FLOW_TOOLS:
            continue
        has_in, has_out = bool(t["inputs"]), bool(t["outputs"])
        if not has_in and not has_out:
            add("high", "unconnected_tool", [t["id"]], f"{label(t)} は、入力にも出力にも接続されていない。")
        elif s not in INPUT_TOOLS and not has_in:
            add("high", "no_input_connection", [t["id"]], f"{label(t)} は入力側が未接続。")
        elif s not in OUTPUT_TOOLS and not has_out:
            add("mid", "no_output_connection", [t["id"]], f"{label(t)} は出力側が未接続で、結果がどこにも使われていない。")

        if t.get("macro"):
            add("info", "macro_not_read", [t["id"]],
                f"{label(t)} はマクロ({t['macro']})。マクロの中身はこのファイルにないので読めていない。")
        elif not t["config_read"] and s not in NON_FLOW_TOOLS:
            add("info", "config_not_read", [t["id"]],
                f"{label(t)} は設定の読み取りに未対応。処理内容は推測しない。")

        cfg = t["config"]
        if s in ("DbFileInput", "DbFileOutput"):
            path = cfg.get("file", "")
            sub = cfg.get("sub", "")
            kind = cfg.get("source_kind")
            if kind in ("absolute-path", "unc"):
                sev = "mid"
                note = "UNC パス" if kind == "unc" else "絶対パス"
                if USER_PATH_RE.search(path):
                    note += "(個人のユーザーフォルダ配下)"
                add(sev, "hardcoded_path", [t["id"]], f"{label(t)} が {note} を直接指定している: {path}", path)
            if path == "":
                add("mid", "empty_path", [t["id"]], f"{label(t)} のファイル/接続先が空。")
            full = path + " " + sub
            if PWD_RE.search(full):
                add("high", "credentials_in_connection", [t["id"]],
                    f"{label(t)} の接続文字列にパスワードが直接書かれている(値は出さない)。")
            elif CRED_RE.search(full):
                add("mid", "user_in_connection", [t["id"]],
                    f"{label(t)} の接続文字列にユーザー名が直接書かれている。")
            if kind == "database-connection" and re.search(r"server\s*=\s*[^;]+", path, re.I):
                add("info", "hardcoded_server", [t["id"]], f"{label(t)} がサーバー名を接続文字列に直接書いている。")
            if s == "DbFileOutput":
                opt = cfg.get("OutputOption", "")
                if opt.lower() in ("overwrite", "overwritefile", "overwrite file (remove)"):
                    add("mid", "output_overwrite", [t["id"]],
                        f"{label(t)} は既存ファイルを上書きする設定({opt}): {path}", path)
                elif opt.lower() == "overwritesheet":
                    add("info", "output_overwrite_sheet", [t["id"]],
                        f"{label(t)} は同名シートを上書きする設定({opt}): {path}", path)
        if s == "Filter":
            expr = cfg.get("expression", "")
            mode = cfg.get("mode", "")
            if mode.lower() == "custom" and not expr:
                add("high", "empty_filter", [t["id"]], f"{label(t)} は Custom モードなのに条件式が空(全件が通る/通らないかは設定からは断定できない)。")
            elif mode.lower() == "simple" and not any(cfg.get("simple", {}).values()):
                add("high", "empty_filter", [t["id"]], f"{label(t)} は Simple モードなのに条件が空。")
            elif not mode and not expr:
                add("high", "empty_filter", [t["id"]], f"{label(t)} は条件が読み取れない(モードも式もない)。")
            anchors = {o["anchor"] for o in t["outputs"]}
            if "True" in anchors and "False" not in anchors:
                add("info", "filter_false_unconnected", [t["id"]],
                    f"{label(t)} の False 側が未接続。条件に合わないレコードは捨てられる。")
        if s == "Join" and not cfg.get("by_record_position"):
            if not cfg.get("join_left") or not cfg.get("join_right"):
                add("high", "join_no_keys", [t["id"]], f"{label(t)} は結合キーが片側または両側で空。")
        if s == "Summarize" and cfg.get("fields") is not None and not cfg["fields"]:
            add("mid", "summarize_empty", [t["id"]], f"{label(t)} は集計の指定が空。")
    return h


def main():
    # Windows の既定(cp932)だと日本語が化けるので、エラー文を含むすべての出力を UTF-8 にする
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        print("使い方: python -I scripts/parse_yxmd.py <file.yxmd>", file=sys.stderr)
        sys.exit(2)
    try:
        result = parse(sys.argv[1])
    except (ET.ParseError, ValueError, OSError) as e:
        print(json.dumps({"error": f"読み取れませんでした: {e}"}, ensure_ascii=False))
        sys.exit(1)
    print(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
