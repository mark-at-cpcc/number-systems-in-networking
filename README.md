# Number Systems in Networking

The course site for Number Systems in Networking (CompTIA Network+, Modules 0 to 4 and Next Steps).

**The content of the course is the Markdown files in `content/`.** The site has one web page, `index.html`. It reads the Markdown file named in the link and displays it with the CPCC style sheets. No HTML page is built or stored for any content item, and there is no build step.

The quizzes are not in this repository. They run in Canvas, and their answer keys are in the instructor package. Do not add quiz files here: this repository is public. The one exception is a self-check question set, which is practice that the page checks for the learner (see "Question sets").

## How the site works

| File or folder | What it is |
|---|---|
| `index.html` | The one page of the site. It is the access point for every content file. |
| `.nojekyll` | Tells GitHub Pages to publish the files exactly as they are. Without it, the `_design` folder and the Markdown files are not served. |
| `content/index.md` | The Course Index: the course settings, the opening text, and the course map. |
| `content/objectives.md` | The course and module learning objectives. Pages take their objectives from this file. |
| `content/module-0` and the other module folders | One Markdown file for each storyboard item, numbered in storyboard order. The line `modules:` in `content/index.md` lists the folders that the site shows. |
| `games/` | The three digital learning tools, exactly as supplied. |
| `_design/` | The two CPCC style sheets and the CPCC script, unchanged from the CPCC Master Style Package. |
| `assets/course-viewer.js` | Reads a Markdown file and places it in the page frame as CPCC components. |
| `assets/course-access.js` | Keyboard and screen reader support for the Module Index bar, the solution bars, and wide tables. |
| `assets/course-questions.js` | Runs a self-check question set: the choices, Check My Answers, the explanations, and Try Again. |
| `tools/` | Checking tools (Python, standard library only). The deployment workflow runs the check before it publishes. |
| `.github/workflows/deploy-pages.yml` | Publishes the repository to GitHub Pages. |
| `.gitignore` | Keeps the cache folders that Python writes out of the repository. |

### Link format

| Link | What it shows |
|---|---|
| `https://ACCOUNT.github.io/REPOSITORY/` | The Course Index |
| `https://ACCOUNT.github.io/REPOSITORY/index.html?page=module-0/how-to-use-this-course` | `content/module-0/01-how-to-use-this-course.md` |
| `https://ACCOUNT.github.io/REPOSITORY/games/binary-byte-challenge.html` | The Binary Byte Challenge |

The page name in a link is the file name without its order number and without `.md`. A link keeps working when a file is given a different order number.

## Publish on GitHub Pages

1. Create a repository, and add every file and folder in this package. Keep the folder layout. Include `.nojekyll` and the `.github` folder; some file windows hide names that begin with a period.
2. In the repository, open **Settings > Pages**. Under **Build and deployment**, set **Source** to **GitHub Actions**.
3. Commit to the `main` branch. The workflow **Deploy Number Systems in Networking** checks the course files and publishes them. The site address is `https://ACCOUNT.github.io/REPOSITORY/`.
4. Open the address, and open one page from the Course Index.
5. If the address is not the one in `content/index.md` (`site_url`), change it there. The instructor tools use it to write the Canvas links.

"Deploy from a branch" (branch `main`, folder `/ (root)`) also works, because `.nojekyll` is present.

## Link the course into Canvas

Add each page to a Canvas module as an **External URL** item, using the link format above. The instructor package holds the Canvas setup sheet, which lists every Canvas item in order with its link or its Canvas file.

## Preview on your computer

`index.html` cannot read the course files when it is opened from a folder (a browser blocks that). Start a small web server in the repository folder, and open the address it gives:

```
python3 -m http.server 8000
```

Then open `http://localhost:8000/`.

## Change the course

- **Change the wording of a page:** edit its Markdown file and commit. The site shows the change after the workflow finishes.
- **Add, remove, rename, or reorder a file:** make the change, and then run `python3 tools/make_index.py`. It rewrites the course map in `content/index.md`.
- **Leave an item off the Course Index:** add `course_index: "hidden"` to the item's header, and run `python3 tools/make_index.py`. The item stays in its module's Module Index bar and in the "Next" line. The Pre-Test is set this way.
- **Add a video:** open the video's file (for example `content/module-0/04-digital-tool-video-tutorials.md`), put the address in `url`, change `status` to `"ready"`, and run `python3 tools/make_index.py`. The video then appears in the Course Index and the Module Index.
- **Check before you commit:** run `python3 tools/check_course.py`. A finding marked High means a page cannot be displayed correctly.

## Review marks

New or changed wording is marked in the Markdown files:

- `{==wording==}` marks wording that is new or changed.
- `{>>note<<}` names where the wording or the facts came from.

Learners do not see the marks. To see them, add `&review=1` to a page link (or `?review=1` to the Course Index link): the marked wording is highlighted, and each note is shown in brackets.

When the review is finished, `python3 tools/accept_marks.py` removes the marks and leaves the wording as it is. Run it with `--dry-run` first.

`{{OPEN: what is needed}}` marks information that the instructor still has to supply. It is shown on the page until it is replaced.

## Writing a page

A content file is a header between two `---` lines, followed by the page text.

```
---
item: "Section 2: Binary"
type: "page"
module: "Module 1"
part: "Learn"
label: "Module 1 - Section 2"
title: "Binary"
subtitle: "Bits, bytes, octets, and the eight placeholders from 128 to 1."
mlos: ["1.1", "1.2"]
---
```

Header values are written in double quotes. `type` is `page`, `quiz` or `assignment` (both run in Canvas), `game`, or `video`.

**Text**

| Write | To get |
|---|---|
| `## Heading`, `### Heading`, `#### Heading` | Headings. The page title comes from the header, so `#` is not used. |
| `**bold**`, `*italic*`, `` `10011011` `` | Bold, italic, and a value set in the code style |
| `[text](address)` | A link. A link to another site or to a game opens in a new tab. |
| `2<sup>7</sup>`, `<sub>`, `<kbd>`, `<br>` | The only HTML that may be typed |
| Lines that begin with `- ` | A bulleted list |
| Lines that begin with `1. ` | A numbered list |
| Lines that begin with `a. ` | A lettered list |
| A row of cells between `\|` marks, then a `\|---\|---\|` row | A table. Write `:---:` to center a column. |

**Blocks.** A block begins with `:::` and a name, and ends with `:::` on its own line. A block cannot sit inside another block.

| Block | Component |
|---|---|
| `::: objectives` | The Learning Objectives box. Left empty, it lists the objectives named in `mlos`. With the one line `@module`, it lists every objective of the module. |
| `::: tech-box` and `::: plain-box` | Technical Overview and In Plain Terms. A title after the name replaces the standard title. |
| `::: callout tip` and `::: callout warning` | On the Job and Where Students Trip. `info` and `danger` are also available. |
| `::: definition Term` | A definition |
| `::: key-concept Title` | A Key Concept box |
| `::: answers Title` | A Show the Answers box. It is left out when the page is printed, so a printed page is a clean worksheet. |
| `::: solution Title` | A Show the Worked Solution bar. It is printed open. |
| `::: summary` | In This Section You Learned |
| `::: questions self-check` | A self-check question set (see "Question sets") |
| `::: module-map` | The items of the module, under Learn, Apply, Assess, and Reflect |
| `::: course-map` | The course map. Used once, in `content/index.md`. |

Not supported: images, code fences, HTML blocks, and lists inside lists. `tools/check_course.py` reports anything it cannot read.

## Question sets

A self-check question set is practice that the page checks for the learner. The learner chooses one answer for each question and selects Check My Answers. The page marks each answer, shows the correct answer, and shows the explanation. Try Again clears the set. The set is ungraded. Nothing is kept, and nothing is sent to Canvas.

```
::: questions self-check
### 1
The text of the first question.
- [ ] A choice
- [x] The correct choice
- [ ] A choice
- [ ] A choice
**Explanation:** Why the correct choice is correct.

### 2
The text of the second question.
...
:::
```

- Each question begins with `###` and its number. One choice is ticked with `[x]`. The explanation line is optional.
- The choices are shown in the order written, lettered A, B, C, and D.
- A title after `self-check` adds a heading above the set.
- The words on the buttons and in the messages are the `label_q_` lines in `content/index.md`.

**A self-check set shows its answers to anyone who opens the Markdown file.** Use it only for practice that the learner is meant to check. A graded quiz, or any question that is also used in a graded quiz, belongs in Canvas. The Reflection Exemplar in Module 0 is the one set in this course.

## Tools

| Command | What it does |
|---|---|
| `python3 tools/check_course.py` | Checks every course file. The deployment workflow runs it before it publishes. |
| `python3 tools/make_index.py` | Rewrites the course map in `content/index.md` from the item files. |
| `python3 tools/accept_marks.py` | Removes the review marks after the review is finished. |
| `python3 tools/coursemd.py --log FILE` | Writes the content log: every marked passage and its note. |

`tools/coursemd.py` reads the Markdown the same way `assets/course-viewer.js` does. The two were tested against each other on every page. If you change one, change the other.

## Limits

- A page needs JavaScript to display. A browser with JavaScript turned off shows a short message instead.
- A self-check question set cannot record a score or limit attempts. It is for practice only.
- The Markdown files are public. Anyone can read a file, including its review notes, at `.../content/module-0/01-how-to-use-this-course.md`.
- The pages were tested in Chrome, at desktop and phone widths. Other browsers and the Canvas mobile app were not tested.

© 2026 Central Piedmont Community College | Information Technology Division
