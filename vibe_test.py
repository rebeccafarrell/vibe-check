import re, subprocess, sys

HTML = "/Users/rfarrell/Desktop/vibe-check-site/index.html"
html = open(HTML).read()

script = re.search(r'<script>([\s\S]*?)</script>', html).group(1)

# Expose the IIFE internals so the scoring engine can be exercised directly.
hook = "globalThis.__T = { LIBRARY, GENRES, MOODS, ENERGY, ERAS, VOCALS, ACTIVITIES, STEPS, answers, scoreSong, computeRanked, getRanked: () => ranked };"
patched = script.replace("  renderIntro();\n})();", "  " + hook + "\n})();")
assert hook in patched, "failed to inject test hook"

stub = """
function fakeEl() {
  var o = {
    style: {}, dataset: {}, textContent: "", innerHTML: "", disabled: false,
    classList: { add: function(){}, remove: function(){}, contains: function(){ return false; } },
    addEventListener: function(){}, append: function(){},
    querySelectorAll: function(){ return []; },
    setAttribute: function(){}, getAttribute: function(){ return null; }
  };
  return o;
}
var document = {
  getElementById: function(){ return fakeEl(); },
  createElement: function(){ return fakeEl(); },
  querySelectorAll: function(){ return []; }
};
var window = { scrollTo: function(){}, addEventListener: function(){} };
var navigator = { clipboard: null };
var setTimeout = function(){ return 0; };
var clearTimeout = function(){};
"""

tests = """
var T = globalThis.__T;
var fails = 0;
function check(name, cond, extra) {
  if (cond) { print("  PASS  " + name); }
  else { print("  FAIL  " + name + (extra ? "  [" + extra + "]" : "")); fails++; }
}

print("Library size: " + T.LIBRARY.length);

// --- data integrity ---
var genreIds = T.GENRES.map(function(g){ return g.id; });
var moodIds  = T.MOODS.map(function(m){ return m.id; });
var actIds   = T.ACTIVITIES.map(function(a){ return a.id; });

var badGenre = T.LIBRARY.filter(function(s){ return genreIds.indexOf(s.genre) < 0; });
check("every song has a known genre", badGenre.length === 0,
  badGenre.map(function(s){ return s.title + ":" + s.genre; }).join(", "));

var badMood = T.LIBRARY.filter(function(s){
  return s.moods.some(function(m){ return moodIds.indexOf(m) < 0; });
});
check("every song mood is a known mood", badMood.length === 0,
  badMood.map(function(s){ return s.title + ":" + s.moods.join("/"); }).join(", "));

var badAct = T.LIBRARY.filter(function(s){
  return s.activities.some(function(a){ return actIds.indexOf(a) < 0; });
});
check("every song activity is a known activity", badAct.length === 0,
  badAct.map(function(s){ return s.title + ":" + s.activities.join("/"); }).join(", "));

var badEnergy = T.LIBRARY.filter(function(s){ return !(s.energy >= 1 && s.energy <= 5); });
check("energy always 1-5", badEnergy.length === 0);

var badYear = T.LIBRARY.filter(function(s){ return !(s.year > 1500 && s.year < 2030); });
check("years plausible", badYear.length === 0);

var dupes = {}, dupList = [];
T.LIBRARY.forEach(function(s){
  var k = s.title + "|" + s.artist;
  if (dupes[k]) dupList.push(k); else dupes[k] = 1;
});
check("no duplicate songs", dupList.length === 0, dupList.join(", "));

// every genre has enough songs to fill a result page
var thin = genreIds.filter(function(g){
  return T.LIBRARY.filter(function(s){ return s.genre === g; }).length < 5;
});
check("every genre has >=5 songs", thin.length === 0, thin.join(", "));

// --- scoring behaviour ---
function ask(genres, mood, energy, era, vocals, activity) {
  T.answers.genres = genres;
  T.answers.mood = mood;
  T.answers.energy = energy;
  T.answers.era = era;
  T.answers.vocals = vocals;
  T.answers.activity = activity;
  T.computeRanked();
  return T.getRanked();
}

// 1. Angry metal workout should return metal.
var r = ask(["metal"], "angry", 5, "any", "either", "workout");
check("metal/angry/workout -> metal top pick", r[0].song.genre === "metal",
  r[0].song.title + " (" + r[0].song.genre + ")");
check("metal query top-5 all metal",
  r.slice(0,5).every(function(x){ return x.song.genre === "metal"; }),
  r.slice(0,5).map(function(x){ return x.song.genre; }).join(","));

// 2. Instrumental request must never return a vocal track at the top.
r = ask(["classical","jazz"], "chill", 1, "any", "no", "study");
check("instrumental request -> instrumental pick", r[0].song.vocals === false,
  r[0].song.title);
check("instrumental top-5 all instrumental",
  r.slice(0,5).every(function(x){ return x.song.vocals === false; }));

// 3. Era filter must be respected.
r = ask(["pop","rock"], "euphoric", 4, "now", "either", "party");
check("2020s filter -> song from 2020 or later", r[0].song.year >= 2020,
  r[0].song.title + " (" + r[0].song.year + ")");

r = ask(["rock","folk"], "nostalgic", 3, "class", "either", "drive");
check("pre-1980 filter -> song before 1980", r[0].song.year < 1980,
  r[0].song.title + " (" + r[0].song.year + ")");

// 4. Low energy request should not return a max-energy track.
r = ask(["classical"], "chill", 1, "any", "no", "sleep");
check("energy 1 -> low energy pick", r[0].song.energy <= 2,
  r[0].song.title + " energy=" + r[0].song.energy);

// 5. Mood should be honoured when genre is broad.
r = ask(["rnb","jazz"], "romantic", 2, "any", "either", "dinner");
check("romantic request -> romantic song", r[0].song.moods.indexOf("romantic") >= 0,
  r[0].song.title + " moods=" + r[0].song.moods.join("/"));

// 6. Reasons are generated so the UI never shows an empty explanation.
check("top pick has at least 2 reasons", r[0].reasons.length >= 2,
  "reasons=" + r[0].reasons.length);

// 7. Every genre, asked for on its own, returns that genre.
var wrong = [];
genreIds.forEach(function(g){
  var res = ask([g], null, 3, "any", "either", null);
  if (res[0].song.genre !== g) wrong.push(g + "->" + res[0].song.genre);
});
check("each genre alone returns that genre", wrong.length === 0, wrong.join(", "));

// 8. Ranking must be fully sorted and cover the whole library.
r = ask(["pop"], "euphoric", 4, "any", "either", "party");
var sorted = true;
for (var i = 1; i < r.length; i++) if (r[i-1].score < r[i].score) sorted = false;
check("results sorted descending", sorted);
check("ranking covers whole library", r.length === T.LIBRARY.length);

// 9. Variety: repeated identical queries shouldn't always give the same track.
var seen = {};
for (var k = 0; k < 40; k++) {
  var rr = ask(["pop"], "euphoric", 4, "any", "either", "party");
  seen[rr[0].song.title] = 1;
}
check("jitter produces >1 possible top pick for same answers",
  Object.keys(seen).length > 1, "distinct=" + Object.keys(seen).length);

// 10. Question count matches the advertised "six questions".
check("exactly 6 questions", T.STEPS.length === 6, "steps=" + T.STEPS.length);

print("");
print(fails === 0 ? "ALL CHECKS PASSED" : fails + " CHECK(S) FAILED");
"""

open("/tmp/vibe_run.js", "w").write(stub + patched + tests)
out = subprocess.run(
    ["/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc", "/tmp/vibe_run.js"],
    capture_output=True, text=True
)
print(out.stdout)
if out.stderr.strip():
    print("STDERR:", out.stderr.strip())
sys.exit(1 if "FAILED" in out.stdout or out.returncode != 0 else 0)
