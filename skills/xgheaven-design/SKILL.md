---
name: xgheaven-design
description: Apply xgheaven's general UI design and interaction conventions when designing, implementing, refactoring, or reviewing web and app interfaces, components, prototypes, and design systems. Use for visual direction, themes, design tokens, buttons, icon actions, dialogs, motion, responsive interaction states, redesigns, and user-facing product copy when no more specific product convention overrides this skill.
---

# Xgheaven Design Guidelines

Apply these rules across frameworks and visual styles. First inspect the product's existing component system and conventions; preserve them unless they conflict with an explicit requirement below.

## Required Rules

### Read the design context first

Before choosing a visual direction, identify:

- The interface kind, such as a tool, dashboard, app shell, content site, or marketing page.
- The primary audience and whether the experience should favor density, guidance, speed, or expression.
- Existing brand assets, component libraries, references, and accessibility constraints.
- The intended visual tone, information density, and amount of motion.

State a short design rationale when the direction is not already explicit. Ask one focused question only when a consequential ambiguity cannot be resolved from context.

### Design light and dark themes together

- Define foreground, background, surface, border, accent, and status colors for every supported theme.
- Check contrast and hierarchy in each theme instead of mechanically inverting colors.
- Verify overlays, disabled states, focus indicators, shadows, illustrations, and system surfaces in each theme.

### Use semantic design tokens

- Express recurring visual meaning through semantic tokens such as `surface-base`, `text-muted`, `border-subtle`, `action-primary`, and named elevation layers.
- Avoid scattering raw colors, spacing values, radii, shadows, and z-index numbers through components when a shared token applies.
- Treat tokens as a stable API: extend them intentionally and avoid component-specific aliases with unclear meaning.
- Follow an existing product token system instead of introducing a parallel vocabulary.

### Complete every relevant state

For each interactive component, implement the applicable default, hover, focus-visible, active, selected, disabled, loading, empty, success, warning, and error states.

- Keep layout stable while loading or updating values.
- Explain errors and provide a recovery action when one exists.
- Never communicate status using color alone.
- Preserve user input when an operation fails unless security or correctness requires clearing it.

### Keep motion accessible and intentional

- Do not use `transition: all`; list the properties that should animate.
- Prefer `transform` and `opacity` for movement and avoid animating layout properties when possible.
- Keep interaction feedback interruptible and restrained.
- Honor `prefers-reduced-motion` for motion beyond simple hover or active feedback.
- Do not let animation delay access to content or completion of a task.

### Add tooltips to icon-only buttons

Treat every button whose visible content is only an icon as requiring a concise tooltip.

- Describe the action, not the icon's appearance: use “删除项目”, not “垃圾桶图标”.
- Show the tooltip on pointer hover and keyboard focus.
- Give the button an accessible name with `aria-label` or equivalent. A tooltip does not replace the accessible name.
- Keep the tooltip available when the button is disabled if users still need to understand its purpose; use a focusable wrapper when the component library requires it.
- Do not add a redundant tooltip when the button already has a persistent visible text label.

```tsx
<Tooltip content="删除项目">
  <IconButton aria-label="删除项目" onClick={removeItem}>
    <TrashIcon aria-hidden="true" />
  </IconButton>
</Tooltip>
```

### Avoid native browser dialogs

Unless the task or existing product convention explicitly requires them, do not use `alert()`, `confirm()`, `prompt()`, or similar browser-native UI.

- Use the product's dialog or modal component for decisions and confirmations.
- Use toast, inline feedback, or banners for informational and error messages.
- For destructive actions, state the target and consequence, and provide clear cancel and confirm actions.
- Preserve focus management, Escape behavior, keyboard navigation, and screen-reader labeling.
- Expose an asynchronous result to application logic instead of wrapping native browser controls.

```ts
const confirmed = await dialogs.confirm({
  title: '删除项目？',
  description: '此操作无法撤销。',
  confirmLabel: '删除',
  tone: 'danger',
})
```

### Avoid meaningless decoration and template data

- Add decoration only when it supports hierarchy, identity, affordance, or comprehension.
- Do not add fake status dots, fake activity, arbitrary metrics, generic people or company names, fake product screenshots, or decorative technical metadata merely to make a screen look complete.
- Use realistic contextual examples and label mock data when users could mistake it for real data.
- Prefer clear, specific product copy over generic marketing phrases.
- Use cards, gradients, glass effects, and shadows only when they communicate structure or elevation.

### Protect structure during redesigns

Audit the current product before changing its visual language. Preserve working behavior and explicitly account for:

- Information architecture, navigation labels, content hierarchy, and discoverability.
- URLs, route slugs, metadata, headings, structured data, internal links, and other SEO-sensitive behavior.
- Form field names, order, validation, autofill semantics, analytics hooks, and submitted data contracts.
- Brand identifiers, legal text, consent flows, and accessibility behavior.

Do not silently change these contracts. Obtain explicit agreement when a redesign requires a breaking structural or semantic change.

## Working Method

1. Read the design context and identify the established component library, tokens, interaction patterns, and accessibility primitives.
2. Verify semantic tokens and light/dark theme parity.
3. Find icon-only actions and add both a tooltip and an accessible name.
4. Find native browser dialogs and replace them with product UI unless explicitly required.
5. Check component states, motion behavior, and keyboard operation.
6. Remove meaningless decoration, misleading placeholders, and template-like copy.
7. For redesigns, verify information architecture, SEO, form semantics, analytics, brand, legal, and accessibility contracts remain intact.
8. Review focus restoration, readable labels, error recovery, and destructive-action clarity.

When reviewing rather than implementing, report violations with the affected component or file and a concrete replacement.
