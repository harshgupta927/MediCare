---
name: "MediCare Clinical SaaS"
description: "A trustworthy, high-clarity healthcare design system combining clinical precision with warm accessibility for patients, doctors, and hospital administrators across India."
---

## Overview

MediCare is a modern healthcare technology platform built for India's patients, clinicians, and hospital administrators. The design system balances **corporate clinical precision** with **calm, human-centered warmth**—evoking the reliability of a leading hospital network paired with the clarity of contemporary SaaS software.

Surfaces stay crisp white and soft clinical blue-tinted off-white, anchored by authoritative deep navy (`#163B65`) and trustworthy primary blue (`#2563EB`). Status colors are strictly semantic, shadows are soft and diffused, and generous whitespace keeps complex medical workflows—from booking appointments to reviewing prescriptions and managing hospital schedules—scannable and stress-free.

## Colors

The palette preserves MediCare's core brand colors (`#2563EB` primary blue, `#163B65` dark navy, `#EFF6FF` light blue, `#16A34A` success green, `#F59E0B` warning amber, `#DC2626` error red) alongside contrast-verified Material semantic roles for both light and dark modes.

- **Brand Blue (`#2563EB`) & Deep Navy (`#163B65`):** Establish medical authority, primary calls to action, and hero/header anchoring.
- **Light Blue (`#EFF6FF`) & Tonal Surfaces:** Provide calm, clinical separation between cards, sidebars, and content sections without heavy borders.
- **Semantic Status Tokens:** Success, warning, and error hues are reserved strictly for appointment states, slot availability, verification badges, and clinical alerts—never decorative use.

```yaml
colors:
  brand-blue: "#2563EB"
  dark-navy: "#163B65"
  light-blue: "#EFF6FF"
  brand-success: "#16A34A"
  brand-warning: "#F59E0B"
  brand-error: "#DC2626"
  light:
    primary: "#004AC6"
    on-primary: "#FFFFFF"
    primary-container: "#2563EB"
    on-primary-container: "#EEEFFF"
    secondary: "#3F608C"
    on-secondary: "#FFFFFF"
    secondary-container: "#AACBFD"
    on-secondary-container: "#345581"
    tertiary: "#943700"
    on-tertiary: "#FFFFFF"
    tertiary-container: "#BC4800"
    on-tertiary-container: "#FFEDE6"
    error: "#BF0715"
    on-error: "#FFFFFF"
    error-container: "#FFDAD6"
    on-error-container: "#93000B"
    background: "#FAF8FF"
    on-background: "#191B23"
    surface: "#FAF8FF"
    surface-dim: "#D9D9E5"
    surface-bright: "#FAF8FF"
    surface-container-lowest: "#FFFFFF"
    surface-container-low: "#F3F3FE"
    surface-container: "#EDEDF9"
    surface-container-high: "#E7E7F3"
    surface-container-highest: "#E1E2ED"
    on-surface: "#191B23"
    surface-variant: "#DFE1F4"
    on-surface-variant: "#434655"
    outline: "#737686"
    outline-variant: "#C3C6D7"
    inverse-surface: "#2E3039"
    inverse-on-surface: "#F0F0FB"
    inverse-primary: "#B4C5FF"
    shadow: "#000000"
    scrim: "#000000"
    success: "#006E2D"
    on-success: "#FFFFFF"
    success-container: "#7FFC97"
    on-success-container: "#002109"
    warning: "#855300"
    on-warning: "#FFFFFF"
    warning-container: "#FFDDB8"
    on-warning-container: "#2A1700"
  dark:
    primary: "#B4C5FF"
    on-primary: "#002A78"
    primary-container: "#2563EB"
    on-primary-container: "#EEEFFF"
    secondary: "#A8C8FA"
    on-secondary: "#07315B"
    secondary-container: "#284A75"
    on-secondary-container: "#9ABAEC"
    tertiary: "#FFB596"
    on-tertiary: "#581E00"
    tertiary-container: "#BC4800"
    on-tertiary-container: "#FFEDE6"
    error: "#FFB4AB"
    on-error: "#690005"
    error-container: "#93000B"
    on-error-container: "#FFDAD6"
    background: "#11131B"
    on-background: "#E1E2ED"
    surface: "#11131B"
    surface-dim: "#11131B"
    surface-bright: "#373942"
    surface-container-lowest: "#0C0E16"
    surface-container-low: "#191B23"
    surface-container: "#1D1F27"
    surface-container-high: "#282A32"
    surface-container-highest: "#32343D"
    on-surface: "#E1E2ED"
    surface-variant: "#434655"
    on-surface-variant: "#C3C6D7"
    outline: "#8D90A0"
    outline-variant: "#434655"
    inverse-surface: "#E1E2ED"
    inverse-on-surface: "#2E3039"
    inverse-primary: "#0053DB"
    shadow: "#000000"
    scrim: "#000000"
    success: "#62DF7D"
    on-success: "#003914"
    success-container: "#005320"
    on-success-container: "#7FFC97"
    warning: "#FFB95F"
    on-warning: "#472A00"
    warning-container: "#653E00"
    on-warning-container: "#FFDDB8"
```

## Typography

MediCare pairs **Instrument Sans** for crisp, authoritative headlines with **Plus Jakarta Sans** for friendly, highly legible UI and clinical body copy, and **Source Code Pro** for medical registration numbers, appointment IDs, dosages, and tabular metrics (`tabular-nums`).

```yaml
typography:
  display-lg:
    fontFamily: "Instrument Sans"
    fontSize: 48px
    fontWeight: 700
    lineHeight: 56px
    letterSpacing: -0.75px
  display-lg-mobile:
    fontFamily: "Instrument Sans"
    fontSize: 32px
    fontWeight: 700
    lineHeight: 40px
    letterSpacing: -0.5px
  headline-lg:
    fontFamily: "Instrument Sans"
    fontSize: 36px
    fontWeight: 700
    lineHeight: 44px
    letterSpacing: -0.5px
  headline-lg-mobile:
    fontFamily: "Instrument Sans"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: -0.25px
  headline-md:
    fontFamily: "Instrument Sans"
    fontSize: 24px
    fontWeight: 600
    lineHeight: 32px
    letterSpacing: -0.25px
  title-lg:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 20px
    fontWeight: 600
    lineHeight: 28px
    letterSpacing: 0px
  title-md:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0.1px
  label-md:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 16px
    letterSpacing: 0.25px
  label-sm:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 11px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.25px
  mono-md:
    fontFamily: "Source Code Pro"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
```

## Layout & Spacing

Public marketing pages use a centered **Fixed-Max-Width Grid** (`1280px` max container with `24px` page margins on desktop and `16px` on mobile) with generous `64px`–`80px` vertical section rhythm. Authenticated Patient, Doctor, and Admin dashboards use a **Fluid 12-Column Grid** paired with a persistent `260px` collapsible left sidebar and `24px` content gutters.

All spacing follows a strict **4px/8px** base scale. Component-internal padding (`12px`–`24px`) stays distinct from page-level section gaps (`48px`–`80px`).

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 64px
  page-margin: 24px
```

## Elevation & Depth

Hierarchy relies on **tonal surface layering** (`surface-container-low` behind `surface-container-lowest` white cards) paired with **soft ambient shadows** on elevated floating elements (such as the hero overlapping info cards, dropdowns, and modals). Low-contrast `1px` `outline-variant` borders separate dense clinical data tables and form inputs without visual heaviness.

## Shapes

Corners are approachable yet structured: `8px` (`DEFAULT`) for buttons and form inputs, `12px` (`md`) for dashboard widgets and doctor cards, `16px` (`lg`) for floating hero information cards and modals, and `9999px` (`full`) for status pills, avatars, and filter chips.

```yaml
rounded:
  sm: 4px
  DEFAULT: 8px
  md: 12px
  lg: 16px
  xl: 24px
  full: 9999px
```

## Motion & Micro-interaction

Motion is calm, crisp, and purposeful. Interactive state changes (button hovers, tab switches, slot selection) resolve in `120ms`; drawers, dropdowns, and modals decelerate smoothly over `220ms`. Nothing loops or bounces, and `prefers-reduced-motion` is respected.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 220ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Tone of voice:** Warm, reassuring, and clinically clear. Never overly casual or robotic. Example: *"Your appointment with Dr. Ananya Sharma is confirmed for tomorrow at 10:30 AM."*
- **Capitalisation:** Sentence case for body copy, form labels, and table cells; Title Case for navigation items, primary buttons, and section headings.
- **Terminology:** Use *Appointment* (not *Booking* or *Visit*), *Consultation Fee* (in `₹` INR), *Medical Records*, and *Digital Prescription*.
- **Action labels:** Use clear verb-object labels (*Book Appointment*, *View Profile*, *Download Prescription*, *Approve Doctor*)—never generic *Submit* or *OK*.
- **Numbers & dates:** Indian Rupee formatting (`₹800`), 12-hour time (`10:30 AM`), and `DD MMM YYYY` dates (`14 Dec 2026`).

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Searchbar** → `@components/searchbar.html` — `searchbar-standard`, `searchbar-with-suggestions`
