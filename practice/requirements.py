"""Deterministic classification of posting text and its supporting excerpts."""

import re

from .posting import clean

LANGUAGES = {
    "python": r"python(?:\s?3)?|pandas",
    "sql": r"sql|postgres(?:ql)?|mysql|sqlite|duckdb|trino|relational databases?",
    "javascript": r"javascript|node\.?js|\becmascript",
    "typescript": r"typescript",
    "java": r"java",
    "c++": r"c\+\+(?:\d+)?",
    "c#": r"c#",
    "c": r"(?-i:C)(?![+#])",
    "go": r"golang|(?-i:Go)",
    "rust": r"rust",
    "bash": r"bash|shell scripting",
    "ruby": r"ruby",
    "kotlin": r"kotlin",
    "swift": r"swift",
    "elixir": r"elixir",
    "scala": r"scala",
    "php": r"php",
    "perl": r"perl",
    "powershell": r"powershell|pwsh",
    "objective-c": r"objective[ -]c",
    "r": r"(?-i:R)(?=\s*(?:[.,/)]|and\b|or\b|programming\b|$))",
}

SKILLS = {
    "algorithms": r"algorithms?|algorithmic|big[- ]o|complexity analysis|אלגוריתמ(?:ים|יקה)",
    "data-structures": r"data structures?|computer science fundamentals",
    "arrays": r"arrays?|vectors? of (?:values|numbers|integers)",
    "binary-search": r"binary search(?! trees?)",
    "two-pointers": r"two[- ]pointer (?:techniques?|algorithms?|approaches?)|two pointers",
    "union-find": r"union[- ]find|disjoint[- ]set (?:union|data structure)s?",
    "number-theory": r"number theory|modular arithmetic",
    "combinatorics": r"combinatorics|combinatorial counting",
    "geometry": r"computational geometry|geometric algorithms?",
    "linked-lists": r"linked[- ]lists?",
    "heaps": r"priority queues?|binary heaps?|min[- ]heaps?|max[- ]heaps?",
    "queues": r"queue data structures?|(?:fifo|blocking|bounded) queues?",
    "stacks": r"stack data structures?|(?:monotonic|lifo) stacks?|(?<!tech )(?<!technology )stacks",
    "backtracking": r"backtracking|backtracking search",
    "sliding-window": r"sliding windows?",
    "greedy": r"greedy algorithms?|greedy approaches?",
    "hash-maps": r"hash\s?(?:maps?|tables?|sets?)",
    "strings": r"string (?:processing|manipulation|parsing)",
    "graphs": r"graphs?|graph traversal|dependency graphs?|topological",
    "trees": r"binary (?:search )?trees?|tree traversal|tries|prefix trees?|trees",
    "sorting": r"sorting|sort algorithms?",
    "dynamic-programming": r"dynamic programming|memoization",
    "object-oriented": r"object[- ]oriented|oop|ood|מונחה עצמים",
    "apis": r"(?:rest(?:ful)?\s+)?apis?|graphql|grpc|http services?|fastapi",
    "backend": r"back[ -]?end|server[- ]side|microservices?|צד שרת",
    "caching": r"cach(?:e|es|ing)|redis|memcached",
    "distributed-systems": r"distributed systems?|distributed computing|microservices?",
    "system-design": r"system design|software design|technical design|architect(?:ures?|ing)|ארכיטקטור(?:ה|ות)",
    "concurrency": r"concurren\w*|multithread\w*|multi-thread\w*|synchronization|thread[- ]safe",
    "asynchronous": r"asynchronous|async(?:/await)?|promises?|event loop",
    "react": r"react(?:\.js)?|next\.?js",
    "frontend": r"front[ -]?end|client[- ]side|web interfaces?|ui development",
    "dom": r"dom|browser apis?|event delegation|html5?",
    "css": r"css|tailwind|responsive (?:design|layout)",
    "accessibility": r"accessibility|a11y|wcag|aria",
    "testing": r"test(?:s|ing| cases?| coverage| automation| frameworks?| suites?)|qa|sdet|quality assurance|verification|pytest|playwright|vitest|ו?בדיק(?:ה|ות)(?: תוכנה)?",
    "test-automation": r"automated test\w*|test automation|qa automation|playwright|cypress|selenium|web automation|אוטומצי(?:ה|ית) לבדיקות|ו?בדיקות אוטומטיות",
    "browser-testing": r"playwright|cypress|selenium|cross[- ]browser|web e2e|"
                       r"(?:end[- ]to[- ]end|e2e) (?:tests?|testing|automation)|(?:tests?|testing) (?:end[- ]to[- ]end|e2e)",
    "flaky-tests": r"flak(?:y|iness|e)(?: (?:tests?|control|detection|rate))?|test flak(?:es?|iness)|intermittent test failures?",
    "api-mocking": r"(?:api|network|request|http) (?:mocking|interception|stubbing)|(?:mock(?:s|ed|ing)?|stub(?:s|bed|bing)?) (?:out )?(?:the )?(?:apis?|requests?|responses?|network calls?)",
    "api-contract": r"api contracts?|contract (?:tests?|testing|harness)",
    "event-loop": r"event loop|microtasks?|task queues?",
    "closures": r"closures?|currying",
    "unit-testing": r"unit test\w*|pytest|jest|vitest|junit|testing library",
    "debugging": r"debug\w*|troubleshoot\w*|root cause analysis|diagnos\w*",
    "performance": r"performance|optimi[sz]\w*|profiling",
    "embedded": r"embedded(?: systems?| linux)?|firmware|microcontrollers?|drivers?|bare[- ]metal",
    "embedded-interfaces": r"embedded hardware interfaces?|spi|i2c|uart",
    "linux": r"linux|posix|unix",
    "memory": r"memory management|memory safety|pointers?|buffer management",
    "bit-manipulation": r"bit manipulation|bitwise|bitmasks?|registers?",
    "data-pipelines": r"(?:data|etl) pipelines?|etl|elt|airflow|dagster|data engineering|data platform|data processing|data ingestion|ו?[בלמ]?עיבוד נתונים",
    "data-validation": r"data quality|data validation|schema validation|validating (?:data|datasets?)|אימות נתונים|איכות נתונים",
    "analytics": r"analytics|data analysis|business intelligence|reporting",
    "sql-joins": r"(?:sql|outer|inner|left|right|cross) joins?|joins|relational databases?",
    "sql-aggregation": r"aggregations?|aggregate functions?|group by",
    "sql-window-functions": r"window functions?",
    "sql-ctes": r"common table expressions?|ctes?",
    "tableau": r"tableau",
    "headless-cms": r"(?:headless|composable) (?:cms|content management systems?)",
    "transactions": r"transactions?|idempoten\w*|data consistency",
    "data-modeling": r"data model\w*|schema design|database (?:design|schema\w*)",
}

ROLE_TOPICS = {
    r"qa\b|sdet\b|quality assurance|test (?:engineer|automation)|verification": [
        "test-automation", "testing", "unit-testing", "debugging"],
    r"front[ -]?end|full[ -]?stack|web developer": ["frontend", "dom", "asynchronous"],
    r"back[ -]?end|full[ -]?stack|api engineer": ["backend", "apis", "data-structures"],
    r"embedded|firmware|systems? (?:software|engineer)|networking": [
        "embedded", "memory", "bit-manipulation", "concurrency"],
    r"data (?:engineer|platform)|analytics engineer|etl": ["data-pipelines", "sql", "data-validation"],
    r"data (?:analyst|scientist)|analytics engineer": ["sql", "analytics", "sql-aggregation"],
    r"software (?:dev(?:elopment)? |applications? )?engineer|developer": ["data-structures", "algorithms"],
}

FORMATS = {
    "live-coding": r"live[- ]coding|pair[- ]programming|coding interview|coding round|technical coding session",
    "take-home": r"take[- ]home|at[- ]home (?:exercise|assignment)",
    "assessment": r"online (?:assessment|coding test)|(?:coding|technical|sql) assessment|timed coding",
    "system-design": r"system design (?:interview|round|exercise|assessment)|architecture (?:interview|round)",
    "sql": r"sql (?:interview|round|exercise|assessment|test)|assessed on (?:advanced )?sql",
    "debugging": r"debugging (?:interview|round|exercise|assessment)",
    "phone-screen": r"phone screen(?:ing)?|recruiter screen(?:ing)?",
    "behavioral": r"behavio[u]?ral (?:interview|round|assessment)",
    "panel": r"panel interview|interview panel",
}

REQUIRED = re.compile(r"^(?:(?:minimum|basic|required|essential|core|key|technical) )?(?:"
                      r"qualifications?|requirements?|skills(?: (?:and|&) experience)?|must[- ]haves?(?: qualifications?)?|"
                      r"knowledge and experiences?|candidates should also have|"
                      r"we(?:'re| are) excited about you because|"
                      r"what (?:you(?:'ll| will)? (?:need|bring)|we(?:'re| are) looking for)|"
                      r"what makes you a great fit|what you bring to the table|about you|"
                      r"who (?:you are|you'll be)|your profile|our ideal candidate|"
                      r"to be successful in this role|you should have|what we require|"
                      r"דרישות(?: (?:התפקיד|המשרה|חובה|סף))?|תנאי סף|כישורים נדרשים|"
                      r"מה (?:אנחנו מחפשים|נדרש|צריך)|למי התפקיד יתאים)(?:\s+for this role)?$", re.I)
PREFERRED = re.compile(r"\b(?:preferred|preferably|ideally|desirable|nice[- ]to[- ]have|bonus|a plus|optional|advantage|יתרון)\b", re.I)
PREFERRED_HEADING = re.compile(r"^(?:preferred|desired|desirable|nice[- ]to[- ]haves?|bonus(?: points)?|optional|"
                               r"additional|great to have|also valuable|advantages?|a (?:big )?plus|"
                               r"יתרונות?|יתרון משמעותי|דרישות יתרון|עדיפות)(?:\s+(?:qualifications?|requirements?|skills|experience|attributes|for))?$", re.I)
RESET = re.compile(r"^(?:(?:key |job |your |role )?responsibilities|benefits|about (?:us|the team|the role)|"
                   r"what (?:we offer|you(?:'ll| will) do)|some things you might work on|"
                   r"(?:our |the )?(?:tech stack|stack|benefits)|why join us|hiring process|interview process|"
                   r"technologies we use|what (?:we offer|you can expect from us)|"
                   r"תיאור התפקיד|תחומי אחריות|מה התפקיד (?:שלך )?יכלול|על החברה|מה אנחנו מציעים|"
                   r"additional information|equal opportunity|how to apply|compensation(?: and benefits)?)$", re.I)
RELATED = re.compile(r"^(?:(?:similar|related|recommended|other|more) (?:jobs|positions|openings)|"
                     r"משרות (?:נוספות|דומות)|עוד משרות)\s*[:.]?$", re.I)
INLINE_HEADING = re.compile(
    r"(?<!\w)(?P<label>required (?:skills|qualifications)|requirements|"
    r"preferred (?:skills|qualifications|experience|attributes)|nice[- ]to[- ]haves?|also valuable|"
    r"advantages?|bonus(?: points)?|responsibilities|benefits|"
    r"מה (?:אנחנו מחפשים|נדרש|צריך)|למי התפקיד יתאים|דרישות(?: (?:התפקיד|המשרה|חובה|סף|יתרון))?|"
    r"תנאי סף|יתרונות?|תיאור התפקיד|תחומי אחריות|משרות (?:נוספות|דומות))\s*[:?](?=\s|[✔•▪●]|$)", re.I,
)
CLAUSE_BOUNDARY = re.compile(
    r"\s*[•▪●✔✓]\ufe0f?\s*|(?<=;)\s+(?!(?i:or)\b)|"
    r"(?<![Ee]\.g\.)(?<![Ii]\.e\.)(?<![BSMbs][Ss]c\.)(?<![BMbm]\.[Ss]c\.)"
    r"(?<=[.!?])\s+(?=(?-i:[A-Zא-ת0-9]))|"
    r"[,;]\s+(?=(?:ideally|preferably)\b)", re.I,
)
QUALIFIED_COMMA = re.compile(r"(\b(?:preferred|required|mandatory|a plus|חובה|יתרון)\)?)\s*,\s*", re.I)
SCRIPT_BOUNDARY = re.compile(r"(?<=[א-ת])(?=[A-Za-z])|(?<=[A-Za-z])(?=[א-ת])")
MANDATORY = re.compile(r"\b(?:must|required|mandatory|minimum|at least)\b|חובה", re.I)
EXPLICIT_MANDATORY = re.compile(r"\b(?:must|required|mandatory)\b|חובה", re.I)
NEGATION = re.compile(r"\b(?:no .{0,60} (?:is )?(?:required|necessary|needed)|not (?:a )?(?:required|must|mandatory)|"
                      r"without .{0,60} experience|לא חובה|לא נדרש(?:ת|ים|ות)?|אינ(?:ו|ה) חובה)\b", re.I)
GATE = re.compile(r"\b(?:experience|proficien\w+|skills?|knowledge|background|familiar\w*|ability|"
                  r"understanding|degree|years?|comfortable|expertise|track record)\b|ניסיון|ידע", re.I)
INTERVIEW_CONTEXT = re.compile(r"\b(?:interview|hiring process|candidates?|you will|you'll|applicants?)\b", re.I)
FORMATS_DIRECT = set(FORMATS) - {"system-design"}
STRICT_C = re.compile(r"(?:[ /,(]C(?=[ ,/).+]|$))|\bC (?:or|and|language|programming)\b")
USUAL_TITLE = re.compile(r"engineer|developer|scientist|analyst|intern|tester|programmer|qa\b|sdet\b|student", re.I)


def lookup(patterns, text):
    text = SCRIPT_BOUNDARY.sub(" ", text)
    return [label for label, pattern in patterns.items()
            if re.search(rf"(?<![\w])(?:{pattern})(?![\w])", text, re.I)
            and (label != "c" or STRICT_C.search(" " + text))]


def qualification_parts(description):
    # Adapted from Job Hunt's qualifications splitter. See docs/JOB-HUNT-LICENSE.txt.
    def separate_heading(match):
        label = match["label"]
        before = match.string[:match.start()].rstrip()
        if (label.lower() in {"requirements", "responsibilities", "benefits", "דרישות"}
                and before and before[-1] not in ".!?;:|•▪●✔✓"):
            return match[0]
        return "\n" + label + ":\n"

    for line in clean(description).splitlines():
        if line.count(" - ") >= 2 or ": -" in line:
            line = re.sub(r"\s+-\s+(?!(?:יתרון|חובה|לא חובה)\b)(?=[A-Zא-ת0-9])", "\n", line)
        line = INLINE_HEADING.sub(separate_heading, line)
        line = QUALIFIED_COMMA.sub(r"\1\n", line)
        for fragment in line.splitlines():
            for part in CLAUSE_BOUNDARY.split(fragment):
                part = " ".join(part.split()).strip(" -–\ufeff\ufe0f")
                if part:
                    yield part


def qualification_clauses(line):
    # A parenthetical preference for a named technology should not downgrade
    # the required skill that surrounds it.
    preferred = []

    def extract(match):
        aside = match[1].strip()
        if not PREFERRED.search(aside) or PREFERRED.fullmatch(aside) or NEGATION.search(aside):
            return match[0]
        if not (lookup(SKILLS, aside) or lookup(LANGUAGES, aside)):
            # A named tool with no catalog tag can still be an optional example.
            if not re.match(r"[\w.-]+\s+(?:preferred|desirable)\b", aside, re.I):
                return match[0]
        preferred.append(aside)
        return " "

    main = " ".join(re.sub(r"\(([^()]+)\)", extract, line).split())
    if main:
        yield main, line
    for aside in preferred:
        yield aside, aside


def add_evidence(mapping, label, line):
    samples = mapping.setdefault(label, [])
    excerpt = line if len(line) <= 200 else line[:197].rsplit(" ", 1)[0] + "..."
    if excerpt not in samples and len(samples) < 2:
        samples.append(excerpt)


def analyze(listing, employer_override=None, title_override=None):
    lines = list(qualification_parts(listing.description))
    title = clean(title_override or listing.title).strip()
    employer = clean(employer_override or listing.employer).strip()
    if not title:
        title = next((match.group(1).strip() for line in lines[:10]
                      if (match := re.match(r"(?:role(?: title)?|title|position)\s*:\s*(.+)", line, re.I))), "")
    if not title:
        title = next((line for line in lines[:4] if len(line) <= 100 and USUAL_TITLE.search(line)
                      and not re.match(r"\w+\s*:", line)), "")
    if not employer:
        employer = next((match.group(1).strip() for line in lines[:10]
                         if (match := re.match(r"(?:employer|company|organization)\s*:\s*(.+)", line, re.I))), "")
    if not employer and " at " in title:
        title, employer = title.rsplit(" at ", 1)
    seniority = "unknown"
    for level, pattern in {
        "entry": r"intern(?:ship)?|junior|entry[- ]level|student|early career|new grad(?:uate)?|engineer i|סטודנט",
        "senior": r"senior|sr\.?|staff|principal|lead|architect|manager|director|engineer iv|בכיר",
        "mid": r"mid[- ]level|engineer ii|engineer iii",
    }.items():
        if re.search(rf"\b(?:{pattern})\b", title, re.I):
            seniority = level
            break

    required, preferred, mentioned, formats = {}, {}, {}, {}
    qualification_excerpts = {"required": [], "preferred": []}
    # Some short postings open with a direct request for a hands-on specialist
    # and enumerate the required work without section headings.
    section = "required" if lines and re.match(r"need (?:an? )?hands-on\b", lines[0], re.I) else "mentioned"
    for line in lines:
        line = line.replace("’", "'")
        if RELATED.fullmatch(line):
            break
        heading, colon, rest = line.partition(":")
        heading = heading.strip(" .!…–-")
        if REQUIRED.fullmatch(heading):
            section = "required"
        elif PREFERRED_HEADING.fullmatch(heading):
            section = "preferred"
        elif RESET.fullmatch(heading):
            if heading.lower().startswith(("equal opportunity", "how to apply", "compensation")):
                break
            section = "mentioned"
        else:
            heading = None
        if heading is not None:
            if not colon or not rest.strip():
                continue
            line = rest.strip()

        for clause, excerpt in qualification_clauses(line):
            found = lookup(SKILLS, clause) + lookup(LANGUAGES, clause)
            if NEGATION.search(clause) or (PREFERRED.search(clause) and not EXPLICIT_MANDATORY.search(clause)):
                category = "preferred"
            elif MANDATORY.search(clause):
                category = "required"
            else:
                category = section
            mapping = {"required": required, "preferred": preferred, "mentioned": mentioned}[category]
            for tag in found:
                add_evidence(mapping, tag, excerpt)
            if category in qualification_excerpts and GATE.search(clause) and len(qualification_excerpts[category]) < 6:
                qualification_excerpts[category].append(excerpt[:200])
        for name in lookup(FORMATS, line):
            if not re.search(r"\b(?:no|without)\b.{0,35}(?:" + FORMATS[name] + ")", line, re.I) and (
                name in FORMATS_DIRECT or INTERVIEW_CONTEXT.search(line) or "interview" in name
                or re.search(r"\b(?:round|assessment|test)\b", line, re.I)
            ):
                add_evidence(formats, name, line)

    for tag in lookup(LANGUAGES, title) + lookup(SKILLS, title):
        add_evidence(mentioned, tag, title)
    inferred = {tag for pattern, tags in ROLE_TOPICS.items() if re.search(pattern, title, re.I) for tag in tags}
    if "sql" in required and re.search(r"back[ -]?end|data|analytics", title, re.I):
        inferred.update({"sql-joins", "sql-aggregation"})
    if lookup(LANGUAGES, title) or (required.keys() | preferred.keys() | mentioned.keys()) & LANGUAGES.keys():
        inferred.add("programming")
    if "react" in required or "react" in mentioned:
        inferred.add("frontend")
    if formats.keys() & {"live-coding", "assessment"}:
        inferred.update({"programming", "algorithms", "data-structures"})
    explicit = required.keys() | preferred.keys() | mentioned.keys()
    return {
        "employer": employer or None, "employer_overridden": bool(employer_override),
        "title": title or None, "seniority": seniority,
        "required": required, "preferred": preferred, "mentioned": mentioned,
        "requirement_excerpts": qualification_excerpts,
        "languages": sorted(explicit & LANGUAGES.keys()), "interview_formats": formats,
        "inferred_topics": sorted(inferred - explicit),
    }
