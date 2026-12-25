# Experiment Studio

A news site ran 32,487 tests to find the headlines people click. This project uses them to show what works, and how often the “winner” was just lucky.

<p align="center"><img src="headlines/film.webp" alt="Two real headlines side by side. One is picked, both show their click rates, and charts show which habits cost clicks" width="100%"></p>

**Download the repo and open [`headlines/index.html`](headlines/index.html) in a browser.** Nothing to install.

| Try this | What it does |
| --- | --- |
| **Which one got more clicks?** | Two real headlines for the same story, with the same picture. Guess which one readers picked. |
| **Ask a question, lose readers** | Question marks cost 12% of the clicks and exclamation marks 13%. Writing about a person brought 10% more. |
| **The winner is never as good as it looks** | A winner that looked 37% better than its group did 19% better with new readers. It came first again only 49% of the time. |
| **Try one of yours** | Type a headline or an email subject and see which of those habits it has. |

There’s more in here: [a survey about manners on planes](#is-it-rude-to-recline), [a factory alarm](#stop-the-line) and [a tool to look up any of the tests](#look-up-any-test).

<details>
<summary>How it works, and its limits</summary>

- [`headlines/measure.py`](headlines/measure.py) compares each headline only with others in its own test that had the same picture, 61,488 headlines in 13,631 tests. Ranges come from resampling whole tests.
- For the winners, it splits each headline’s readers in half at random, picks the winner on one half and scores it on the other.
- `python -m headlines.measure` works it all out again, and `node headlines/build.mjs` packs the page.
- These are averages. Headlines with a question differ from the rest in other ways too, so adding or removing one won’t change your clicks by exactly 12%. It’s one site, ten years ago.
- Tests from June 25, 2013 to January 10, 2014 are left out, because [the archive’s keepers warn](https://upworthy.natematias.com/2024-06-upworthy-archive-update.html) that readers may not have been shared out fairly then.
</details>

## Is it rude to recline?

<p align="center"><img src="docs/screenshots/survey.webp" alt="An airline safety card. One hundred seated flyers turn red as they call something rude, and a chart shows men and women disagreeing about babies on planes" width="100%"></p>

In 2014 a news site reported that 41% of flyers think reclining your seat is rude. This project takes the same 1,040 answers and shows how much weight they can carry.

**Download the repo and open [`survey/index.html`](survey/index.html) in a browser.** Nothing to install.

- **The wrong people answered.** Only 11% had stopped at high school, against 42% of adults. Matching the sample to the country moves the answer to **44%**, give or take 5.
- **Matching has a price.** 837 answers end up worth about **385**.
- **Most “differences” are luck.** Split nine questions by age, sex, schooling and so on, and 26 of 144 comparisons look real. After allowing for that many tries, **5** do.
- **What’s left is worth knowing.** 44% of men call it rude to bring a baby on a plane. 18% of women do. And 75% of people who never recline say reclining is rude, against 19% of those who usually do.

Every table can be downloaded as a spreadsheet, with margins and a note on which differences hold up.

<details>
<summary>How it works, and its limits</summary>

- [`survey/tabulate.py`](survey/tabulate.py) weights people by raking to national figures for sex, age and schooling, widens the margins to match, and applies Holm’s correction across all 144 comparisons.
- `python -m unittest tests.test_survey` finds the same weights with a general-purpose optimizer, checks the margins by resampling, and reproduces the published 41%.
- `python -m survey.build` recomputes everything.
- Weighting fixes only what it’s told about. People who join online panels may differ in other ways, and the heaviest person counts 5.3 times. The survey groups age 60 with 45 to 59, so one fifth of the 60 to 64 group moves down to match.
- Survey: [FiveThirtyEight](https://github.com/fivethirtyeight/data/tree/master/flying-etiquette-survey), collected by SurveyMonkey, CC BY 4.0. Country figures: [2010 Census, table DP-1](https://files.hawaii.gov/dbedt/census/Census_2010/demographic/demo_profile/2010demoprof_us.pdf), and the March 2013 Current Population Survey through [NCES table 104.30](https://nces.ed.gov/programs/digest/d13/tables/dt13_104.30.asp). Font: Figtree, SIL Open Font License.
</details>

## Stop the line?

<p align="center"><img src="docs/screenshots/linewatch.webp" alt="Three alarm rules on the same chip factory data: one stops the line 15 times, the others once" width="100%"></p>

A factory measures what it makes and plots it on a **control chart**. When a point falls outside the limits, someone stops the line. Set the limits wrong and the factory keeps stopping for nothing.

**Download the repo and open [`linewatch/index.html`](linewatch/index.html) in a browser.** Nothing to install. It uses 450 real line-width measurements from a chip factory, published by the U.S. National Institute of Standards and Technology (NIST).

- **15 stops or 1.** On 30 boxes of wafers, the textbook limits raise 15 alarms. They assume all boxes are alike, but 54% of the variation is between boxes. Limits set from box-to-box differences raise one.
- **A fault no alarm would catch.** The top of a wafer prints wider than the middle on 89 of 90 wafers. It never changes, so no chart flags it, but it can be fixed.
- **Fast or calm, not both.** A slider shows how long four rules take to notice a real shift, and how often each cries wolf.
- **Check the ruler.** Five probes measured the same wafers. Probe 2362 read low in all 10 comparisons.

<details>
<summary>How it is checked, and its limits</summary>

- The split of variation matches the figures NIST publishes for this data (0.2645, 0.0500 and 0.1755).
- Waiting times match published tables: 370 and 43.9 points for three-sigma limits, about 92 for the Western Electric rules, about 500 for the running average (EWMA).
- `python -m linewatch.build` recomputes everything. `python -m unittest tests.test_linewatch` runs the tests.
- Limits come from the same 30 boxes they judge, as in a first study of any line. Nobody recorded which boxes were truly faulty, so the alarms on real data cannot be scored as right or wrong. Waiting times assume bell-shaped, unrelated points.
- The files carry NIST's public-domain notice. NIST does not endorse this project.
</details>

## Look up any test

<p align="center"><img src="docs/screenshots/lookup.webp" alt="A search for climate, with six versions of one story and their click rates" width="100%"></p>

Search all 150,817 headlines, see who won and whether the gap is bigger than luck. You can save a comparison, lock it so it can’t be changed later, and download it. A second page checks a test of your own and works out how many people you need before you start.

It needs Python 3.11 to 3.13.

```sh
pip install -r requirements.txt
python run.py --port 8909
```

Then open http://127.0.0.1:8909. The first start takes about half a minute while it builds its database.

<details>
<summary>How it is checked, and its limits</summary>

- A second program that shares no code with the first checks every original row, and recalculates 413 real tests with 1,308 comparisons. The two never differ by more than 0.00000000000003.
- Other checks kill the program halfway through a save, change the data on purpose to make sure it’s noticed, and run the whole thing in a real browser.
- 25,424 tests count. The other 7,063 are there to look at, but don’t get a winner.
- When several headlines are compared at once, a gap has to be bigger to count. That can’t cover searching through thousands of tests for a surprising one.
- Nobody recorded when or why each test was stopped, or whether the same person was counted twice.
- The formulas are in [METHODS.md](METHODS.md).
</details>

## Where the data comes from

Headlines: Matias, Munger, Aubin Le Quéré and Ebersole, [The Upworthy Research Archive](https://upworthy.natematias.com/), CC BY 4.0. The files here are the published ones, unchanged, and [more about them is here](archive/ATTRIBUTION.md). Code is MIT. Fonts: Passion One and Asap, SIL Open Font License.
