from models import GraphLink, GraphNode, Setting

DEPARTMENT_BY_TYPE = {
    "chemistry": "chem_dept",
    "biology": "bio_dept",
    "math": "math_dept",
    "idc": "idc_dept",
    "seminar": "idc_dept",
    "hss": "hss_dept",
}


def graph_part(name):
    return {"nodes": [n.to_dict() for n in GraphNode.ordered(graph=name)],
            "links": [l.to_dict() for l in GraphLink.ordered(graph=name)]}


def full_graph():
    nodes = [node for name in GraphNode.GRAPHS for node in graph_part(name)["nodes"]]
    links = (
        graph_part("structure")["links"]
        + level_links(nodes)
        + graph_part("prerequisites")["links"]
        + semester_links(nodes, set(Setting.get("astro_minor_courses")))
    )
    return {"nodes": nodes, "links": links}


def level_links(nodes):
    links = []
    for node in nodes:
        if "level" not in node:
            continue
        elective = node["type"] == "iitm-elective"
        links.append({
            "source": node["level"],
            "target": node["id"],
            "strength": 0.75,
            "color": "iitmOptional" if elective else "iitm",
            "distance": 72 if elective else 82,
        })
    return links


def semester_links(nodes, astro_minor):
    links = []
    for node in nodes:
        semester, node_id = node.get("semester"), node["id"]
        if isinstance(semester, int):
            links.append({"source": f"sem{semester}", "target": node_id, "strength": 1})
            if node["type"] in DEPARTMENT_BY_TYPE:
                links.append({"source": node_id, "target": DEPARTMENT_BY_TYPE[node["type"]], "strength": 0.5})
            if node_id.startswith("PHY") and semester < 5:
                links.append({"source": node_id, "target": "physics_core", "strength": 0.6})
            if semester >= 5:
                links.append({"source": node_id, "target": "physics_major", "strength": 0.6})
            if node_id in astro_minor:
                links.append({"source": node_id, "target": "astro_minor", "strength": 0.7})
        elif semester:
            links.append({"source": semester, "target": node_id, "strength": 1})
            if node_id.startswith("tifr_phy"):
                links.append({"source": node_id, "target": "tifr_core_summary", "strength": 0.35,
                              "color": "tifr", "distance": 90})
    return links
