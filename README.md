# Asteroid Research

A structured guide to observing, modelling, and interpreting small bodies, by Mithilesh Kumar and Upasana Rai.

The book manuscript is `Asteroid Research Encyclopedia.tex`.

An associated web edition lives in [`web/`](web/README.md), with searchable chapters, rendered equations and diagrams, responsive navigation, and light/dark reading modes. It is generated directly from the manuscript using:

```sh
python3 web/scripts/build.py
python3 web/scripts/check.py
```

Read the [web edition on GitHub Pages](https://quantumresearch.center/asteroid/). On pushes to `main`, GitHub Actions builds and checks the site, then publishes the contents of `web/dist/`.

See the [web edition instructions](web/README.md) for prerequisites, previewing, and deployment.
