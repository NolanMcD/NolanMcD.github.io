---
title: Screenplays
permalink: /screenplays/
description: Original screenplays and screenplay transcriptions by Nolan McDermott.
---

<p class="screenplays-intro">Original work and transcriptions from studying how films move from page to screen. For essays and explanations, visit <a href="{{ '/blog/' | relative_url }}">the blog</a>.</p>

<section aria-labelledby="completed-screenplays">
  <h2 id="completed-screenplays">Completed</h2>
  {% assign completed = site.screenplay_pages | where: 'status', 'completed' | sort: 'order' %}
  {% for screenplay in completed %}
    {% include screenplay-entry.html screenplay=screenplay %}
  {% endfor %}
</section>

<section aria-labelledby="unfinished-screenplays">
  <h2 id="unfinished-screenplays">Unfinished</h2>
  <ul>
    {% assign unfinished = site.screenplay_pages | where: 'status', 'unfinished' | sort_natural: 'title' %}
    {% for screenplay in unfinished %}
      <li><a href="{{ screenplay.url | relative_url }}">{{ screenplay.title | escape }}</a></li>
    {% endfor %}
  </ul>
</section>

<aside class="screenplay-wip" aria-labelledby="blood-manatees-title">
  <div>
    <p class="eyebrow">Work in progress</p>
    <h2 id="blood-manatees-title">Blood Manatees</h2>
    <p>An interactive screenplay about surveillance and spying. Read the scenes and operate the airport terminal as Ewen Walker.</p>
  </div>
  <a href="{{ '/blood-manatees/' | relative_url }}">Enter the current draft <span aria-hidden="true">→</span></a>
</aside>
