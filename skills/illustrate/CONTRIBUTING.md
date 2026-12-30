# Contributing

Thanks for wanting to add to illustrate. The aim of the project is one thing: name a thing, and get a page that shows it cut open and working, in the manner of an illustrated reference book. A change that serves that aim is welcome.

## Where help is wanted

The project has one author so far, and these are the parts that would gain most from more hands. If one interests you, open an issue or say so on an open one, and we can talk it through before you start.

- **A page you know well.** If you know engines, pumps, locks or anatomy, open a page in the gallery and say what is not true about it. This needs no code and has found real mistakes.
- **Touch screens and phones.** The slider, the transport and the turning of the drawing are barely tested there.
- **Fewer builds per page.** A model needs 12 to 17 builds to finish a page. Finding where it gets stuck, and a message or a starter that would have saved a build, is real progress.
- **A close-up that follows a turning part.** A close-up follows a part that swings or slides, but a pedal or a crank leaves its circle on every turn.
- **Small labels and moving parts.** A small label can end up under the drawing when a part moves; today the author has to take the label out.

## Good things to send

- **A page that came out wrong.** Open an issue with what you asked for, the model you used, the subject file (`.json`) and a screenshot. This is the most useful report there is.
- **A new finished example.** A subject file in `examples/` for a thing the skill does not show yet.
- **A missing shape, motion or material.** If you had to write a script to draw something the build should have drawn for you, say what it was.
- **A clearer message or guide.** If a build message sent you the wrong way, quote it.

## Before you open a pull request

1. Run the tests: `py tests/run_tests.py` (or `python3`). They take several minutes and must end with `all cases pass`.
2. Build your page and look at it: `py scripts/build.py your-subject.json`, then `py scripts/look.py your-subject.html`. The page's own check should say "no problems".
3. If you changed the runtime or the scripts, rebuild the jet engine example and make sure its page looks as it did.

## Rules of the house

- **A subject is data, not code.** A subject file is plain JSON; the validator decides what is allowed. A pull request that adds a new key also adds its check, its message and a test.
- **Standard library only.** The scripts need nothing but Python; the page needs no network.
- **Facts carry a source.** Every "Did you know?" has a link and a quote that stands on that page; `py scripts/quotes.py` checks it.
- **Your own drawing and your own words.** Do not copy artwork or text from books, sites or other projects.
- **Things, not ideas.** Whole people, whole animals and abstract ideas are out of scope for now.
- **One change at a time.** A small pull request with one purpose is reviewed sooner than a large one with several.

By sending a contribution you agree that it is released under the project's [MIT licence](LICENSE).
