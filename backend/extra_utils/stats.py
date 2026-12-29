from collections import Counter

BAR_MIN, BAR_MAX = 28, 112


def _bar_height(value, largest):
    if not value:
        return 0
    if largest <= 1:
        return BAR_MAX
    return round(BAR_MIN + (value - 1) / (largest - 1) * (BAR_MAX - BAR_MIN))


def publication_stats(publications):
    papers, citations = Counter(), Counter()
    for pub in publications:
        papers[int(pub.year)] += 1
        citations[int(pub.year)] += pub.citations

    years, running = [], 0
    for year in range(min(papers), max(papers) + 1) if papers else []:
        running += citations[year]
        years.append({"year": year, "papers": papers[year], "cumulative_citations": running})

    most_papers = max((y["papers"] for y in years), default=0)
    for y in years:
        y["paper_height"] = _bar_height(y["papers"], most_papers)
        y["citation_height"] = _bar_height(y["cumulative_citations"], running)
    return {"papers": len(publications), "citations": running, "years": years}
