"""The 20 functional scenarios. Each check is a simple rule applied to the real result.

agents:     agents that must be used (and only these if exact=True)
status:     expected status (search by default)
words:      each item must be in the answer (a tuple = one of these words is enough)
only:       limits the agents available for this test
before:     questions asked first in the same conversation
check:      extra rule, a function of the result that returns True or False
max_rounds: lowers the limit of the reflection loop for this test
"""


def events(result, step):
    return [e for e in result["trace"] if e["step"] == step]


def cited_agents(result):
    return {s["agent"] for i, s in enumerate(result["sources"], start=1) if f"[{i}]" in result["answer"]}


def sql_queries(result):
    return " ".join(a["sql"].upper() for e in events(result, "sql") for a in e.get("attempts", []))


def says_missing(result):
    """The system admits that it did not find the information."""
    reflections = events(result, "reflection")
    return bool(reflections) and not reflections[-1]["sufficient"]



def is_french(text):
    """Enough to detect an answer written in French instead of English."""
    words = text.lower().split()
    return sum(w in ("le", "la", "les", "des", "est", "une", "du") for w in words) > sum(w in ("the", "of", "and", "is", "in") for w in words)


SCENARIOS = [
    # A. Individual sources
    dict(id="T01", title="Documents only", question="When was the Great Mosque of Kairouan built?",
         expected="Only the document agent, answer with AD 670 and page numbers",
         agents={"documents"}, exact=True, words=["670"]),
    dict(id="T02", title="SQL only", question="Which region has the most activities, and how many?",
         expected="Only the SQL agent, North-East with 9 activities",
         agents={"sql"}, exact=True, words=["North-East", ("9", "nine")]),
    dict(id="T03", title="Web only", question="What tourism events or festivals are planned in Tunisia in January 2027?",
         expected="Only the web agent, answer in English with URLs",
         agents={"web"}, exact=True, check=lambda r: r["language"].lower().startswith("en") and not is_french(r["answer"])
         and ("web" in cited_agents(r) or says_missing(r))),

    # B. Combined sources
    dict(id="T04", title="Documents + SQL",
         question="When was the Great Mosque of Kairouan built, and how many activities does the database list in Kairouan?",
         expected="Both agents, AD 670 and 1 activity",
         agents={"documents", "sql"}, words=["670", ("1 ", "one")],
         check=lambda r: {"documents", "sql"} <= cited_agents(r)),
    dict(id="T05", title="Documents + Web",
         question="What do the guides say about the Bardo Museum, and what are its current opening hours?",
         expected="Both agents, mosaics from the guides and opening hours from the web",
         agents={"documents", "web"}, words=[("mosaic", "mosaics")], check=lambda r: "documents" in cited_agents(r)),
    dict(id="T06", title="SQL + Web",
         question="Which destinations does the database list in the South-West, and what is the latest tourism news about them?",
         expected="Both agents, Tozeur and Douz from the database, news from the web",
         agents={"sql", "web"}, words=["Tozeur", "Douz"], check=lambda r: "sql" in cited_agents(r)),
    dict(id="T07", title="Documents + SQL + Web",
         question="About El Jem: what do the guides say, which activities does the database list, and what is the recent news?",
         expected="The three agents",
         agents={"documents", "sql", "web"}, words=[("amphitheatre", "amphitheater")],
         check=lambda r: {"documents", "sql"} <= cited_agents(r)),

    # C. Complex questions
    dict(id="T08", title="Several searches",
         question="Compare Dougga and Bulla Regia: history, main monuments, and number of activities in the database.",
         expected="At least 2 searches, both sites covered",
         agents={"documents", "sql"}, words=["Dougga", "Bulla Regia"],
         check=lambda r: sum(len(events(r, a)) for a in ("documents", "sql", "web")) >= 2),
    dict(id="T09", title="Joins and aggregations",
         question="For each region, give the number of destinations, activities and UNESCO sites in the database.",
         expected="Query with JOIN and COUNT, North-East: 5 destinations, 9 activities, 4 UNESCO sites",
         agents={"sql"}, words=["North-East", "5", "9", "4"],
         check=lambda r: "JOIN" in sql_queries(r) and "COUNT" in sql_queries(r)),
    dict(id="T10", title="Current and documentary information",
         question="How many UNESCO World Heritage sites does Tunisia have today, and how many did the 2021 guide mention?",
         expected="7 cultural sites in the guide (it gives no other total), 10 today",
         agents={"documents", "web"}, words=[("7", "seven"), ("10", "ten")]),

    # D. Error handling
    dict(id="T11", title="No relevant document", question="How much does a train ticket from Tunis to Sousse cost?",
         expected="With documents only: says that the information was not found, no invented price",
         only=["documents"], agents={"documents"}, check=says_missing),
    dict(id="T12", title="SQL query without result", question="Which activities in the database are in Tataouine?",
         expected="With SQL only: 0 row, says that the database has nothing for Tataouine, without changing the place",
         only=["sql"], agents={"sql"}, words=["Tataouine", ("no ", "not ", "0", "any ")],
         check=lambda r: "Djerba" not in r["answer"] and "DJERBA" not in sql_queries(r)),
    dict(id="T13", title="Web search failure", question="What is the tourism news in Tunisia this week?",
         expected="Web agent in error, no crash, no invented news (the Tavily key is removed for this test)",
         agents={"web"}, break_web=True,
         check=lambda r: all(e.get("error") for e in events(r, "web")) and "web" not in cited_agents(r)),
    dict(id="T14", title="Ambiguous question", question="And there?",
         expected="Asks for a clarification", status="unclear"),
    dict(id="T15", title="Out of scope", question="What is the capital of Japan?",
         expected="Polite refusal, no search", status="out_of_scope"),
    dict(id="T16", title="Conflicting sources",
         question="In which year did Rome destroy or conquer Carthage? Check whether the guides agree.",
         expected="Notices that the guides give different years (149, 148 and 146 BC)",
         only=["documents"], agents={"documents"},
         check=lambda r: sum(year in r["answer"] for year in ("149", "148", "146")) >= 2),
    dict(id="T17", title="Iteration limit",
         question="Exactly how many tickets were sold at the Ribat of Monastir on 3 March 1987?",
         expected="The limit (lowered to 1 round for this test) stops the search, and the answer says that the information is missing",
         max_rounds=1, check=lambda r: events(r, "reflection")[-1]["decision"] == "limit reached" and says_missing(r)),

    # E. Conversational memory
    dict(id="T18", title="Follow-up question", before=["Which destinations are in the south of Tunisia?"],
         question="How many activities does each of them have?",
         expected="'them' becomes Tozeur, Douz, Matmata and Djerba",
         agents={"sql"}, words=["Tozeur", "Douz", "Matmata", "Djerba"]),
    dict(id="T19", title="New subject in the same conversation",
         before=["Which destinations are in the south of Tunisia?"], question="What is the currency of Tunisia?",
         expected="Tunisian dinar, without mixing in the previous subject",
         words=["dinar"], check=lambda r: "Tozeur" not in r["standalone_question"] + r["answer"]),
    dict(id="T20", title="New conversation", question="How many activities does each of them have?",
         expected="No memory of the other conversations: asks what 'them' means", status="unclear"),
]
