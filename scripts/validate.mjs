import { access, readFile, readdir } from 'node:fs/promises'
import path from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'
import { parseDocument } from 'yaml'

const repositoryRoot = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '..',
)
const skillsRoot = path.resolve(repositoryRoot, process.argv[2] ?? 'skills')
const allowedFrontmatterKeys = new Set([
  'allowed-tools',
  'description',
  'license',
  'metadata',
  'name',
])
const skillNamePattern = /^[a-z0-9]+(?:-[a-z0-9]+)*$/
const markdownLinkPattern = /!?\[[^\]]*\]\(([^)]+)\)/g

const errors = []
const warnings = []

function report(collection, file, message) {
  collection.push(`${path.relative(repositoryRoot, file)}: ${message}`)
}

async function exists(file) {
  try {
    await access(file)
    return true
  } catch {
    return false
  }
}

function parseYaml(source, file, label) {
  const document = parseDocument(source, {
    prettyErrors: true,
    uniqueKeys: true,
  })

  if (document.errors.length > 0) {
    for (const error of document.errors)
      report(errors, file, `${label}: ${error.message}`)
    return null
  }

  const value = document.toJS()
  if (!value || typeof value !== 'object' || Array.isArray(value)) {
    report(errors, file, `${label} must be a YAML mapping`)
    return null
  }
  return value
}

function splitFrontmatter(content, file) {
  const match = content.match(/^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/)
  if (!match) {
    report(errors, file, 'missing or invalid YAML frontmatter')
    return null
  }
  return {
    body: content.slice(match[0].length),
    yaml: match[1],
  }
}

function validateFrontmatter(frontmatter, directoryName, file) {
  for (const key of Object.keys(frontmatter)) {
    if (!allowedFrontmatterKeys.has(key))
      report(errors, file, `unsupported frontmatter key '${key}'`)
  }

  const name = frontmatter.name
  if (typeof name !== 'string' || name.trim().length === 0) {
    report(errors, file, "'name' must be a non-empty string")
  } else {
    if (name.length > 64) report(errors, file, `'name' exceeds 64 characters`)
    if (!skillNamePattern.test(name))
      report(errors, file, `'name' must use lowercase kebab-case`)
    if (name !== directoryName)
      report(errors, file, `'name' must match directory '${directoryName}'`)
  }

  const description = frontmatter.description
  if (typeof description !== 'string' || description.trim().length === 0) {
    report(errors, file, "'description' must be a non-empty string")
  } else {
    if (description.length > 1024)
      report(errors, file, `'description' exceeds 1024 characters`)
    if (/[<>]/.test(description))
      report(errors, file, `'description' cannot contain angle brackets`)
  }
}

function normalizeLinkTarget(rawTarget) {
  const target = rawTarget.trim().replace(/^<|>$/g, '')
  const unquoted = target.match(/^(\S+)(?:\s+["'][^"']*["'])?$/)?.[1]
  return unquoted ?? target
}

async function validateLinks(content, skillRoot, file) {
  for (const match of content.matchAll(markdownLinkPattern)) {
    const target = normalizeLinkTarget(match[1])
    if (/^(?:[a-z]+:|#|\/)/i.test(target)) continue

    let decodedTarget
    try {
      decodedTarget = decodeURIComponent(target.split('#', 1)[0])
    } catch {
      report(errors, file, `link has invalid URL encoding: ${target}`)
      continue
    }

    if (!decodedTarget) continue

    const resolved = path.resolve(path.dirname(file), decodedTarget)
    const relativeToSkill = path.relative(skillRoot, resolved)
    if (relativeToSkill.startsWith('..') || path.isAbsolute(relativeToSkill)) {
      report(
        errors,
        file,
        `relative link escapes the skill directory: ${target}`,
      )
    } else if (!(await exists(resolved))) {
      report(errors, file, `relative link does not exist: ${target}`)
    }
  }
}

async function validateOpenAiMetadata(skillRoot, skillName) {
  const file = path.join(skillRoot, 'agents', 'openai.yaml')
  if (!(await exists(file))) return

  const metadata = parseYaml(await readFile(file, 'utf8'), file, 'openai.yaml')
  if (!metadata) return

  const interfaceMetadata = metadata.interface
  if (
    !interfaceMetadata ||
    typeof interfaceMetadata !== 'object' ||
    Array.isArray(interfaceMetadata)
  ) {
    report(errors, file, "'interface' must be a YAML mapping")
    return
  }

  for (const key of ['display_name', 'short_description', 'default_prompt']) {
    if (
      typeof interfaceMetadata[key] !== 'string' ||
      interfaceMetadata[key].trim().length === 0
    )
      report(errors, file, `'interface.${key}' must be a non-empty string`)
  }

  if (typeof interfaceMetadata.short_description === 'string') {
    const length = [...interfaceMetadata.short_description].length
    if (length < 25 || length > 64)
      report(
        errors,
        file,
        `'interface.short_description' must be 25-64 characters`,
      )
  }

  if (
    typeof interfaceMetadata.default_prompt === 'string' &&
    !interfaceMetadata.default_prompt.includes(`$${skillName}`)
  ) {
    report(
      errors,
      file,
      `'interface.default_prompt' must mention $${skillName}`,
    )
  }

  for (const key of ['icon_small', 'icon_large']) {
    const target = interfaceMetadata[key]
    if (
      typeof target === 'string' &&
      !(await exists(path.resolve(path.dirname(file), target)))
    )
      report(errors, file, `'interface.${key}' does not exist: ${target}`)
  }
}

async function validateSkill(skillRoot) {
  const directoryName = path.basename(skillRoot)
  const skillFile = path.join(skillRoot, 'SKILL.md')
  if (!(await exists(skillFile))) {
    report(errors, skillRoot, 'SKILL.md is required')
    return
  }

  const content = await readFile(skillFile, 'utf8')
  const parts = splitFrontmatter(content, skillFile)
  if (!parts) return

  const frontmatter = parseYaml(parts.yaml, skillFile, 'frontmatter')
  if (frontmatter) validateFrontmatter(frontmatter, directoryName, skillFile)

  if (parts.body.trim().length === 0)
    report(errors, skillFile, 'instruction body cannot be empty')
  if (content.split(/\r?\n/).length > 500)
    report(warnings, skillFile, 'SKILL.md exceeds the recommended 500 lines')

  await validateLinks(content, skillRoot, skillFile)
  await validateOpenAiMetadata(skillRoot, directoryName)
}

async function main() {
  if (!(await exists(skillsRoot))) {
    report(errors, skillsRoot, 'skills directory does not exist')
  } else {
    const entries = await readdir(skillsRoot, { withFileTypes: true })
    const skillDirectories = entries
      .filter((entry) => entry.isDirectory() && !entry.name.startsWith('.'))
      .sort((a, b) => a.name.localeCompare(b.name))

    if (skillDirectories.length === 0)
      report(errors, skillsRoot, 'no skills found')

    for (const entry of skillDirectories)
      await validateSkill(path.join(skillsRoot, entry.name))
  }

  for (const warning of warnings) console.warn(`WARN ${warning}`)
  for (const error of errors) console.error(`ERROR ${error}`)

  if (errors.length > 0) {
    console.error(`\nValidation failed with ${errors.length} error(s).`)
    process.exitCode = 1
  } else {
    console.log(
      `Validated ${path.relative(repositoryRoot, skillsRoot)}: ${warnings.length} warning(s).`,
    )
  }
}

await main()
