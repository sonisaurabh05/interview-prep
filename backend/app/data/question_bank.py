"""The curated question bank.

Each concept is a "|"-separated list of spellings; the first one is shown to the user.
The rule-based evaluator checks which concepts an answer mentions. HR and behavioral
questions have no concepts, because there is no expected content to look for.
"""
from dataclasses import dataclass

ROLES = [
    "Software Engineer",
    "Web Developer",
    "Data Scientist",
    "Product Manager",
    "UI/UX Designer",
    "DevOps Engineer",
    "Mobile Developer",
    "QA Engineer",
    "Forward Deployed Engineer",
]

SE, WEB, DS, PM, UX, OPS, MOB, QA, FDE = ROLES
CODERS = (SE, WEB, DS, OPS, MOB, QA, FDE)
BUILDERS = (SE, WEB, OPS, MOB, FDE)

CATEGORIES = {
    "technical": "Technical",
    "hr": "HR",
    "behavioral": "Behavioral",
    "coding": "Coding",
    "system_design": "System design",
}
DIFFICULTIES = {"easy": "Easy", "medium": "Medium", "hard": "Hard"}
EXPERIENCE_LEVELS = {"entry": "Entry level", "mid": "Mid level", "senior": "Senior"}

TECH_STACKS = {
    SE: ["Python", "JavaScript", "Java", "SQL", "Docker", "AWS"],
    WEB: ["JavaScript", "React", "Node.js", "CSS", "SQL"],
    DS: ["Python", "SQL", "Machine Learning"],
    PM: [],
    UX: ["Figma", "CSS"],
    OPS: ["Docker", "Kubernetes", "AWS", "Linux", "Python"],
    MOB: ["React Native", "JavaScript"],
    QA: ["Selenium", "SQL", "Python"],
    FDE: ["Python", "React", "Docker", "Kubernetes", "AWS", "SQL"],
}


@dataclass(frozen=True)
class Question:
    key: str
    category: str
    difficulty: str
    topic: str
    text: str
    concepts: tuple[str, ...] = ()
    roles: tuple[str, ...] | None = None  # None means every role
    tech: tuple[str, ...] = ()


def _q(key, category, difficulty, topic, text, concepts="", roles=None, tech=()):
    parts = tuple(c.strip() for c in concepts.split(";") if c.strip())
    return Question(key, category, difficulty, topic, text, parts, roles, tech)


T, C, S, B, H = "technical", "coding", "system_design", "behavioral", "hr"

QUESTIONS: tuple[Question, ...] = (
    # ── Technical: Software Engineer ─────────────────────────────────────────
    _q("se-rest-graphql", T, "medium", "APIs", "Explain the difference between REST and GraphQL APIs.",
       "endpoints|endpoint|resource; over-fetching|over-fetch|overfetch|under-fetch; schema|typed|type system; single endpoint|one endpoint|query language; caching|cache", (SE, WEB, FDE)),
    _q("se-quicksort", T, "easy", "Algorithms", "What is the time complexity of quicksort?",
       "O(n log n)|n log n|nlogn; worst case|o(n^2)|n squared|quadratic; pivot; partition; in-place|in place|stack space", (SE,)),
    _q("se-slow-query", T, "medium", "Databases", "Describe how you would optimise a slow database query.",
       "index|indexes|indices; query plan|explain|execution plan; joins|join; caching|cache; measuring|measure|profile|benchmark|slow query log", (SE, WEB, FDE), ("SQL",)),
    _q("se-closures", T, "medium", "JavaScript", "Explain the concept of closures in JavaScript.",
       "lexical scope|scope; outer function|enclosing|outer; retained variables|remember|retain|access to variables; private state|private|encapsulat; callbacks|callback|event handler", (SE, WEB, MOB), ("JavaScript",)),
    _q("se-microservices", T, "medium", "Architecture", "What are microservices and when would you use them?",
       "independent deployment|independently|deploy; monolith; service boundaries|bounded context|loosely coupled|decoupl; network overhead|latency|network; team autonomy|teams|team; observability|monitoring|tracing", (SE, OPS, FDE)),
    _q("se-process-thread", T, "easy", "Operating systems", "What is the difference between a process and a thread?",
       "memory space|address space|shared memory|share memory; context switch|context switching; concurrency|concurrent|parallel; synchronisation|synchronization|lock|mutex|race condition; isolation|isolated", (SE, OPS)),
    _q("se-acid", T, "medium", "Databases", "What do the ACID properties guarantee in a database transaction?",
       "atomicity|atomic; consistency|consistent; isolation|isolated; durability|durable; rollback|roll back|commit", (SE, DS, FDE), ("SQL",)),
    _q("se-python-gil", T, "hard", "Python", "What is Python's GIL, and how does it affect the way you write concurrent code?",
       "global interpreter lock|one thread|single thread; CPU-bound|cpu bound; I/O-bound|io-bound|i/o bound|io bound; multiprocessing|processes; asyncio|async|event loop", (SE, DS, FDE), ("Python",)),
    _q("se-java-gc", T, "hard", "Java", "How does garbage collection work in the JVM, and when does it become a problem?",
       "heap; generations|young generation|old generation|generational; reachability|reachable|gc roots|references; pauses|pause|stop-the-world|stop the world; tuning|tune|heap size|g1", (SE,), ("Java",)),

    # ── Technical: Web Developer ─────────────────────────────────────────────
    _q("web-crp", T, "medium", "Browser performance", "What is the critical rendering path?",
       "DOM; CSSOM; render tree; layout|reflow; paint|painting; render-blocking|blocking|defer|async", (WEB,)),
    _q("web-cors", T, "medium", "Web security", "Explain how the browser handles CORS.",
       "origin|same-origin; preflight|options request|options; headers|access-control-allow-origin|header; credentials|cookies; server decides|server responds|server", (WEB, SE)),
    _q("web-flex-grid", T, "easy", "CSS", "Describe the difference between Flexbox and CSS Grid.",
       "one-dimensional|one dimension|single axis|1d; two-dimensional|two dimension|rows and columns|2d; alignment|align|justify; content-driven|content; page layout|overall layout|layout", (WEB, UX), ("CSS",)),
    _q("web-hooks", T, "easy", "React", "What are React hooks and why were they introduced?",
       "state|usestate; side effects|useeffect|effects; function components|functional components|function component; reuse logic|custom hook|reuse|reusable; class components|classes|lifecycle", (WEB, MOB, FDE), ("React", "React Native")),
    _q("web-http-cache", T, "medium", "Networking", "How does HTTP caching work?",
       "Cache-Control|cache control|max-age; ETag; validation|304|revalidat|if-none-match; CDN|proxy; browser cache|browser; invalidation|cache busting|stale|fingerprint", (WEB, SE)),
    _q("web-node-loop", T, "hard", "Node.js", "How does the Node.js event loop handle thousands of connections on one thread?",
       "non-blocking|nonblocking|asynchronous|async; event loop|phases|queue; libuv|thread pool; callbacks|promises|callback; CPU-bound|cpu bound|blocking|worker threads", (WEB, SE), ("Node.js",)),
    _q("web-react-render", T, "hard", "React", "A React page feels slow while typing. How do you find and fix the cause?",
       "profiler|devtools|measure; re-render|rerender|renders; memoisation|memo|usememo|usecallback; state location|colocate|lift|move state|state; virtualisation|virtualization|windowing|debounce", (WEB, FDE), ("React",)),
    _q("web-a11y", T, "easy", "Accessibility", "How do you make a custom dropdown accessible?",
       "keyboard|arrow keys|tab; ARIA|aria-expanded|role; focus management|focus; screen reader|screen readers; native element|semantic|select", (WEB, UX)),

    # ── Technical: Data Scientist ────────────────────────────────────────────
    _q("ds-overfitting", T, "easy", "Machine learning", "Explain overfitting and how to prevent it.",
       "training vs test error|unseen data|generalis|generaliz|test data; regularisation|regularization|l1|l2|dropout; cross-validation|cross validation|validation; more data|augmentation; simpler model|complexity|early stopping", (DS,), ("Machine Learning",)),
    _q("ds-bias-variance", T, "medium", "Machine learning", "What is the bias-variance trade-off?",
       "bias; variance; underfitting|underfit; overfitting|overfit; model complexity|complexity; total error|error", (DS,), ("Machine Learning",)),
    _q("ds-new-project", T, "medium", "ML workflow", "Describe the steps you would take for a new ML project.",
       "problem definition|business|objective|goal; data exploration|eda|explore|data quality; baseline; evaluation metric|metric|metrics; deployment|deploy|production; monitoring|drift|monitor", (DS,), ("Machine Learning",)),
    _q("ds-cross-validation", T, "easy", "Model evaluation", "What is cross-validation?",
       "folds|k-fold|fold; training and validation split|train|validation; averaged score|average|mean; data leakage|leakage; time series|stratified", (DS,), ("Machine Learning",)),
    _q("ds-precision-recall", T, "easy", "Model evaluation", "Explain precision vs recall.",
       "false positives|false positive; false negatives|false negative; trade-off|tradeoff|threshold; F1|f1 score; class imbalance|imbalanced|cost", (DS,), ("Machine Learning",)),
    _q("ds-ab-test", T, "hard", "Experimentation", "How would you design an A/B test for a new recommendation model?",
       "hypothesis; randomisation|randomization|random; sample size|power|statistical power; primary metric|metric|guardrail; significance|p-value|confidence interval; novelty effect|duration|seasonality", (DS, PM)),
    _q("ds-window-fn", T, "medium", "SQL", "When would you use a SQL window function instead of GROUP BY?",
       "keeps rows|each row|without collapsing|row level; partition by|partition; ranking|rank|row_number; running total|cumulative|moving average; aggregate|aggregation", (DS, SE), ("SQL",)),

    # ── Technical: Product Manager ───────────────────────────────────────────
    _q("pm-backlog", T, "medium", "Prioritisation", "How do you prioritise a product backlog?",
       "impact|value; effort|cost; framework|rice|moscow|ice|kano; strategy|goals|okr; user evidence|data|customer|research; stakeholders|stakeholder", (PM,)),
    _q("pm-framework", T, "easy", "Decision making", "Describe a framework you use for product decisions.",
       "problem; options|alternatives|trade-off; criteria|principles; evidence|data; reversible|risk|decision", (PM,)),
    _q("pm-feature-success", T, "medium", "Metrics", "How do you measure the success of a feature?",
       "success metric|metric|kpi; baseline|before; adoption|activation|usage; retention|engagement; guardrail|counter metric|negative; experiment|a/b", (PM,)),
    _q("pm-stakeholders", T, "medium", "Stakeholder management", "How do you handle conflicting stakeholder requirements?",
       "listen|understand|underlying need; shared goal|goal|objective; data|evidence; trade-off|tradeoffs|compromise; communicate|transparent|document", (PM,)),
    _q("pm-roadmap", T, "hard", "Strategy", "Walk me through building a product roadmap.",
       "vision|strategy; outcomes|goals|okr; discovery|research|customer; prioritise|prioritize|prioritisation; themes|now next later|timeline|quarter; review|update|communicate", (PM,)),
    _q("pm-metric-drop", T, "hard", "Metrics", "Weekly active users fell 15% overnight. How do you investigate?",
       "data quality|tracking|instrumentation|logging; segment|platform|region|cohort; recent release|release|deploy|change; external factors|holiday|seasonality|competitor; hypothesis|hypotheses; next step|rollback|communicate", (PM, DS)),

    # ── Technical: UI/UX Designer ────────────────────────────────────────────
    _q("ux-ui-difference", T, "easy", "Fundamentals", "What is the difference between UX and UI?",
       "user needs|experience|journey|whole; visual|interface|look; usability|usable; interaction|interactive; research|testing", (UX,)),
    _q("ux-process", T, "medium", "Design process", "Describe your design process end-to-end.",
       "research|interview; define problem|problem; ideation|sketch|explore; prototype|wireframe; usability testing|test; iterate|iteration; handoff|developers", (UX,), ("Figma",)),
    _q("ux-research", T, "medium", "User research", "How do you conduct user research?",
       "research question|goal|objective; interviews|interview; recruiting|recruit|participants|sample; surveys|survey|analytics|quantitative; synthesis|affinity|themes|patterns; bias|leading questions", (UX, PM)),
    _q("ux-accessibility", T, "medium", "Accessibility", "What accessibility guidelines do you follow?",
       "WCAG; contrast|colour contrast|color contrast; keyboard; screen reader|alt text|labels; touch targets|target size|text size; testing with users|audit|test", (UX, WEB)),
    _q("ux-feedback", T, "easy", "Collaboration", "How do you handle design feedback from engineers?",
       "constraints|feasib|technical; ask why|questions|understand; user goal|user need|rationale; compromise|alternative|trade-off; involve early|early|collaborat", (UX,)),
    _q("ux-design-system", T, "hard", "Design systems", "How would you introduce a design system into a product that already has five button styles?",
       "audit|inventory; tokens|token; components|component library; adoption|migration|migrate|incremental; governance|contribution|documentation; engineers|engineering|developers", (UX, WEB), ("Figma", "CSS")),

    # ── Technical: DevOps Engineer ───────────────────────────────────────────
    _q("ops-docker-vm", T, "easy", "Containers", "Explain the difference between Docker and a VM.",
       "shared kernel|kernel; hypervisor|guest os|operating system; isolation|isolated; lightweight|size|overhead; startup time|start|boot; image|images|portable", (OPS, SE, FDE), ("Docker",)),
    _q("ops-blue-green", T, "medium", "Deployment", "What is blue-green deployment?",
       "two environments|identical environments|two identical; traffic switch|switch|load balancer|router; rollback|roll back; zero downtime|downtime; database migrations|database|schema; cost|double", (OPS, FDE)),
    _q("ops-pod-failure", T, "medium", "Kubernetes", "How does Kubernetes handle pod failure?",
       "restart policy|restart; ReplicaSet|deployment|desired state|replicas; liveness probe|liveness|health check; readiness probe|readiness; rescheduling|reschedule|scheduler|another node; CrashLoopBackOff|backoff", (OPS, FDE), ("Kubernetes",)),
    _q("ops-pipeline", T, "medium", "CI/CD", "Describe a CI/CD pipeline you've built.",
       "build; automated tests|test|tests; artifact|image|registry; staging|environments|environment; deployment|deploy|release; rollback|approval|monitoring", (OPS, QA, FDE)),
    _q("ops-monitoring", T, "easy", "Observability", "What monitoring tools have you used?",
       "metrics|prometheus|cloudwatch|datadog; dashboards|grafana|dashboard; alerting|alert|alerts|pagerduty; logs|elk|loki|logging; tracing|trace|opentelemetry|jaeger", (OPS,), ("AWS",)),
    _q("ops-linux-slow", T, "medium", "Linux", "A Linux server is responding slowly. What do you check, and in what order?",
       "CPU|load average|top|htop; memory|swap|free; disk I/O|iostat|disk; network|connections|netstat|ss ; logs|journalctl|dmesg; recent change|deploy|change", (OPS, SE), ("Linux",)),
    _q("ops-secrets", T, "hard", "Security", "How do you manage secrets across environments?",
       "secret manager|vault|secrets manager|kms; never in git|not in git|repository|source control|commit; rotation|rotate; least privilege|iam|access control|permissions; audit|logging; encryption|encrypted", (OPS, FDE, SE), ("AWS", "Kubernetes")),

    # ── Technical: Mobile Developer ──────────────────────────────────────────
    _q("mob-rn-native", T, "easy", "React Native", "What is the difference between React Native and native development?",
       "shared codebase|one codebase|cross-platform|cross platform; bridge|jsi|native modules|native module; performance; platform APIs|swift|kotlin; development speed|hot reload|faster", (MOB,), ("React Native",)),
    _q("mob-deep-links", T, "medium", "Navigation", "How do you handle deep linking in a mobile app?",
       "URL scheme|scheme; universal links|app links; routing|navigation|route; authentication|logged in|login; cold start|not installed|fallback|background", (MOB,)),
    _q("mob-lifecycle", T, "easy", "React Native", "Explain the lifecycle of a React Native component.",
       "mount|mounting; update|re-render|updating; unmount|cleanup|clean up; useEffect|componentdidmount; state|props", (MOB,), ("React Native",)),
    _q("mob-flatlist", T, "medium", "Performance", "How do you optimise FlatList performance?",
       "keyExtractor|key; getItemLayout; memoisation|memo|react.memo|usecallback; windowSize|initialnumtorender|batch; image caching|images|image; virtualisation|virtualiz|virtualis", (MOB,), ("React Native",)),
    _q("mob-offline", T, "hard", "Offline", "What strategies do you use for offline-first apps?",
       "local database|sqlite|realm|local storage; sync|synchronise|synchronize; conflict resolution|conflict|last write; queue|retry; optimistic UI|optimistic; network state|connectivity", (MOB,)),
    _q("mob-battery", T, "hard", "Performance", "Users report your app drains their battery. How do you diagnose it?",
       "profiler|instruments|battery historian|profile; background work|background; location|gps; network requests|polling|network; wake locks|wakelock|wake; batching|batch|schedule", (MOB,)),

    # ── Technical: QA Engineer ───────────────────────────────────────────────
    _q("qa-black-white", T, "easy", "Fundamentals", "What is the difference between black-box and white-box testing?",
       "internal code|source code|internal; inputs and outputs|input|output|behaviour|behavior; coverage|branch|path; boundary values|equivalence|boundary; who tests|developer|tester", (QA,)),
    _q("qa-pyramid", T, "easy", "Test strategy", "Explain test pyramid structure.",
       "unit tests|unit; integration tests|integration; end-to-end|e2e|ui tests; speed|fast|slow; cost|maintenance|flaky|brittle", (QA, SE)),
    _q("qa-automate-what", T, "medium", "Test strategy", "How do you choose what to automate vs test manually?",
       "repetition|repeat|regression|frequently; stability|stable; risk|critical; exploratory|usability; cost|roi|maintenance|effort", (QA,)),
    _q("qa-login", T, "medium", "Test design", "Describe how you would test a login feature.",
       "valid credentials|happy path|valid; invalid credentials|invalid|wrong password; lockout|rate limit|brute force; security|sql injection|xss|password; session|timeout|token|remember me; accessibility|browsers|devices", (QA,)),
    _q("qa-regression", T, "easy", "Fundamentals", "What is regression testing?",
       "existing functionality|still works|existing; after changes|change|changes|new code; automated suite|automat|suite; selection|prioritis|prioritiz|subset; CI|pipeline|release", (QA,)),
    _q("qa-flaky", T, "hard", "Automation", "Your Selenium suite fails randomly one run in ten. What do you do?",
       "explicit waits|wait|waits|timing; test isolation|isolation|independent|shared state; selectors|locators|data-testid; quarantine|retry; logs|screenshots|trace|root cause; environment|test data", (QA,), ("Selenium",)),
    _q("qa-api", T, "medium", "API testing", "How do you test a REST API beyond checking for a 200 response?",
       "schema|contract; error cases|4xx|negative|invalid; authentication|authorisation|authorization|permissions; data state|database|side effects; performance|load|latency; idempotency|boundary|pagination", (QA, SE)),

    # ── Technical: Forward Deployed Engineer ─────────────────────────────────
    _q("fde-onsite-bug", T, "medium", "Customer debugging", "A customer's deployment works in your environment but fails in theirs. How do you debug it?",
       "reproduce|replicate; logs|log; environment differences|configuration|config|version; network|firewall|proxy|dns; permissions|iam|credentials; communicate|update the customer|customer", (FDE,)),
    _q("fde-scope", T, "medium", "Scoping", "A customer asks for a custom feature two days before launch. How do you decide what to build?",
       "underlying problem|problem|need; launch risk|risk; workaround|smaller|minimal|mvp; reusable|core product|product team|generalis|generaliz; expectations|communicate|agree", (FDE,)),
    _q("fde-data-integration", T, "hard", "Integration", "How would you integrate a customer's legacy database with your product?",
       "discovery|schema|data model; batch or streaming|batch|streaming|cdc|etl; data quality|validation|validate; security|vpn|encryption|read-only|access; idempotency|idempotent|retry|failure; monitoring|alert", (FDE, SE), ("SQL", "Python")),
    _q("fde-k8s-customer", T, "hard", "Deployment", "You need to deploy your product into a customer's own cloud account. What do you plan for?",
       "infrastructure as code|terraform|helm; IAM|permissions|least privilege; networking|vpc|private; upgrades|update|versioning; observability|logs|monitoring|support access; compliance|security review|data residency", (FDE, OPS), ("Kubernetes", "AWS")),

    # ── Coding ───────────────────────────────────────────────────────────────
    _q("code-two-sum", C, "easy", "Arrays and hashing", "Given an array of integers and a target, return the indices of two numbers that add up to the target. Explain your approach and its complexity.",
       "hash map|dictionary|hashmap|dict|map; complement|target -|target minus; O(n)|linear; brute force|nested loop|o(n^2); edge cases|duplicate|no solution|empty", CODERS),
    _q("code-palindrome", C, "easy", "Strings", "Check whether a string is a palindrome, ignoring case and punctuation. Explain your approach and its complexity.",
       "two pointers|pointers|pointer; normalise|lowercase|lower|filter|isalnum; O(n)|linear; space complexity|o(1)|constant space; edge cases|empty", CODERS),
    _q("code-fizz-refactor", C, "easy", "Code quality", "You inherit a 200-line function with nested if statements. How do you refactor it safely?",
       "tests first|tests|test; small steps|incremental|small; extract function|extract|smaller functions; early return|guard clause; naming|names|readab; review|version control|commit", CODERS),
    _q("code-valid-parens", C, "easy", "Stacks", "Determine whether a string of brackets is balanced. Explain your approach and its complexity.",
       "stack; matching pairs|matching|map|pair; empty at end|empty stack|empty; O(n)|linear; edge cases|odd length|unmatched", CODERS),
    _q("code-longest-substr", C, "medium", "Sliding window", "Find the length of the longest substring without repeating characters. Explain your approach and its complexity.",
       "sliding window|window; set or map|hash|set|map; left pointer|move left|shrink|left; O(n)|linear; edge cases|empty|unicode", CODERS),
    _q("code-lru", C, "medium", "Data structures", "Design an LRU cache with O(1) get and put. Explain your approach.",
       "hash map|dictionary|hashmap|map; doubly linked list|linked list|ordereddict; eviction|evict|least recently; O(1)|constant; capacity|thread safety|update existing", CODERS),
    _q("code-merge-intervals", C, "medium", "Sorting", "Merge a list of overlapping intervals. Explain your approach and its complexity.",
       "sort|sorting; compare with last|previous|last; overlap|overlapping; O(n log n)|n log n; edge cases|empty|contained|touching", CODERS),
    _q("code-second-salary", C, "medium", "SQL", "Write a query that finds the second-highest salary in each department. Explain your approach.",
       "DENSE_RANK|rank|row_number|window; partition by|partition; order by|descending|desc; ties|tie|duplicate; null|no second|only one", CODERS, ("SQL",)),
    _q("code-debounce", C, "medium", "JavaScript", "Implement a debounce function in JavaScript and explain where you would use it.",
       "setTimeout|timer|timeout; clearTimeout|clear|cancel; closure; this and arguments|apply|arguments|args; search input|typing|resize|scroll", (SE, WEB, MOB, FDE), ("JavaScript", "React", "Node.js")),
    _q("code-graph-cycle", C, "hard", "Graphs", "Detect whether a directed graph has a cycle. Explain your approach and its complexity.",
       "depth-first search|dfs|depth first; recursion stack|visiting|colour|color|state; topological sort|kahn|in-degree|indegree; O(V + E)|v+e|vertices; disconnected|every node|all nodes", CODERS),
    _q("code-median-stream", C, "hard", "Heaps", "Find the median of a stream of numbers. Explain your approach and its complexity.",
       "two heaps|heap|heaps|priority queue; max heap|max-heap|lower half; min heap|min-heap|upper half; balance|rebalance|size; O(log n)|log n; even and odd|average|even", CODERS),
    _q("code-rate-limiter", C, "hard", "Concurrency", "Implement a rate limiter that allows N requests per user per minute. Explain your approach.",
       "sliding window|token bucket|fixed window|leaky; per-user key|per user|key|user id; expiry|expire|clean up|evict|ttl; concurrency|lock|atomic|race; distributed|redis|shared", CODERS),

    # ── System design ────────────────────────────────────────────────────────
    _q("sd-url-shortener", S, "easy", "Web services", "Design a URL shortener.",
       "requirements|scale|traffic|estimate; key generation|base62|hash|unique id; database|key-value|storage; caching|cache|redis; redirect|301|302; collision|expiry|analytics|rate limit", BUILDERS),
    _q("sd-file-upload", S, "easy", "Storage", "Design a service that lets users upload and share files.",
       "object storage|s3|blob; metadata|database; presigned URL|signed url|direct upload; access control|permissions|authentication; size limits|chunk|multipart|resumable; virus scan|validation|cdn", BUILDERS),
    _q("sd-notifications", S, "medium", "Messaging", "Design a notification system that sends email, push and SMS.",
       "queue|message broker|kafka|rabbitmq|sqs; workers|consumer|worker; user preferences|preferences|opt out; retries|retry|dead letter; deduplication|idempoten|duplicate; providers|provider|fallback; monitoring|metrics", BUILDERS),
    _q("sd-chat", S, "medium", "Real-time systems", "Design a one-to-one chat application.",
       "WebSocket|websockets|long polling; message storage|database|cassandra; delivery status|acknowledg|read receipt|delivered; ordering|sequence|timestamp; offline users|offline|push notification; scaling connections|scale|load balancer|pub/sub|horizontal", BUILDERS),
    _q("sd-dashboard", S, "medium", "Data pipelines", "Design an analytics dashboard that stays fast over a billion events.",
       "pre-aggregation|aggregate|rollup|materialised|materialized; columnar storage|clickhouse|bigquery|column; ingestion|stream|kafka|batch; partitioning|partition|shard; caching|cache; freshness|latency|trade-off", (SE, WEB, OPS, FDE, DS)),
    _q("sd-ml-serving", S, "medium", "ML systems", "Design a system that serves a recommendation model to a live website.",
       "feature store|features|feature; online or offline inference|batch|real-time|online; latency|cache|caching; model versioning|version|registry|rollback; monitoring|drift; A/B testing|experiment|shadow", (DS, SE)),
    _q("sd-feed", S, "hard", "Scalability", "Design a social news feed for 100 million users.",
       "fan-out on write|fan-out|fanout|push; fan-out on read|pull|on read; celebrity problem|celebrity|hybrid|hot; caching|cache|redis; ranking|rank; pagination|cursor; sharding|shard|partition", BUILDERS),
    _q("sd-payments", S, "hard", "Reliability", "Design a payment processing service that never charges a customer twice.",
       "idempotency key|idempotency|idempotent; ledger|double entry|audit; transactions|transaction|atomic|acid; retries|retry|timeout; reconciliation|reconcile; state machine|status|pending; compliance|pci|encryption|token", BUILDERS),
    _q("sd-multi-region", S, "hard", "Availability", "How would you take a single-region service to multiple regions?",
       "replication|replicate|replica; consistency|eventual|conflict; routing|dns|latency-based|load balancer; failover|disaster|rto|rpo; data residency|compliance|gdpr; cost|complexity; testing failover|chaos|drill", BUILDERS),

    # ── HR ───────────────────────────────────────────────────────────────────
    _q("hr-challenging-project", H, "easy", "Experience", "Tell me about a challenging project you worked on."),
    _q("hr-deadlines", H, "easy", "Work style", "How do you handle tight deadlines?"),
    _q("hr-conflict", H, "medium", "Teamwork", "Describe a situation where you had a conflict with a teammate."),
    _q("hr-five-years", H, "easy", "Career goals", "Where do you see yourself in 5 years?"),
    _q("hr-why-company", H, "medium", "Motivation", "Why do you want to work at our company?"),
    _q("hr-introduce", H, "easy", "Introduction", "Tell me about yourself."),
    _q("hr-weakness", H, "medium", "Self-awareness", "What is your biggest weakness, and what are you doing about it?"),
    _q("hr-leaving", H, "medium", "Motivation", "Why are you leaving your current role?"),
    _q("hr-salary", H, "hard", "Negotiation", "What are your salary expectations?"),
    _q("hr-gap", H, "hard", "Self-awareness", "What would your last manager say you need to improve?"),
    _q("hr-hire-you", H, "hard", "Motivation", "Why should we hire you over someone with more experience?"),

    # ── Behavioral ───────────────────────────────────────────────────────────
    _q("beh-learn-fast", B, "easy", "Learning", "Tell me about a time you had to learn something quickly."),
    _q("beh-helped-teammate", B, "easy", "Teamwork", "Tell me about a time you helped a teammate succeed."),
    _q("beh-proud", B, "easy", "Achievement", "Describe the piece of work you are most proud of."),
    _q("beh-mistake", B, "medium", "Ownership", "Tell me about a mistake you made at work and how you handled it."),
    _q("beh-disagree", B, "medium", "Influence", "Describe a time you disagreed with a decision. What did you do?"),
    _q("beh-priorities", B, "medium", "Prioritisation", "Tell me about a time you had several urgent tasks at once."),
    _q("beh-feedback", B, "medium", "Learning", "Tell me about a time you received difficult feedback."),
    _q("beh-ambiguity", B, "hard", "Ambiguity", "Describe a time you had to make a decision without enough information."),
    _q("beh-influence", B, "hard", "Influence", "Tell me about a time you convinced people who did not report to you."),
    _q("beh-failure", B, "hard", "Ownership", "Tell me about a project that failed. What was your part in it?"),
    _q("beh-raise-bar", B, "hard", "Leadership", "Describe a time you raised the standard of your team's work."),
)
