const EMAIL_RE = /[A-Za-z0-9.\-+_]+@[A-Za-z0-9.\-+_]+\.[A-Za-z]+/g
const PHONE_RE = /(?:(?:\+?\d{1,3}[\s\-().]*)?(?:\d[\s\-().]*){9,15})/g
const YEAR_RE = /\b(19\d{2}|20\d{2}|21\d{2})\b/g

const SKILLS_KEYWORDS = [
  'python', 'javascript', 'typescript', 'java', 'c++', 'c#', 'go', 'rust', 'ruby', 'php',
  'react', 'vue', 'angular', 'svelte', 'node.js', 'express', 'django', 'flask',
  'sql', 'mongodb', 'postgresql', 'mysql', 'redis', 'cassandra',
  'aws', 'azure', 'gcp', 'kubernetes', 'docker', 'terraform',
  'git', 'ci/cd', 'jenkins', 'github', 'gitlab',
  'html', 'css', 'sass', 'tailwind', 'bootstrap',
  'rest api', 'graphql', 'websockets',
  'machine learning', 'tensorflow', 'pytorch', 'scikit-learn', 'nlp',
  'agile', 'scrum', 'jira', 'confluence',
  'linux', 'unix', 'windows', 'macos',
  'oop', 'solid', 'design patterns', 'microservices',
]

const EDUCATION_KEYWORDS = [
  'school', 'college', 'university', 'univers', 'institution', 'academy', 'faculty', 'institute', 'polytechnic', 'campus',
]

const DEGREE_KEYWORDS = [
  'b.tech', 'btech', 'b.e', 'bachelor', 'master', 'm.tech', 'mtech', 'mba', 'b.sc', 'm.sc', 'bs', 'ms', 'phd', 'doctorate', 'diploma',
]

const SECTION_TITLES = {
  skills: ['skills', 'technical skills', 'core skills', 'competencies', 'expertise', 'technical expertise'],
  experience: ['experience', 'work experience', 'professional experience', 'employment history', 'internships'],
  education: ['education', 'academic background', 'academics', 'qualifications', 'academic qualifications'],
  summary: ['summary', 'professional summary', 'profile', 'objective', 'about', 'professional profile'],
}

export const parseResumeText = (rawText) => {
  const lines = rawText.split('\n').map((l) => l.trim()).filter(Boolean)
  const lowerText = rawText.toLowerCase()
  const email = extractEmail(rawText)

  return {
    name: extractName(lines, email),
    email,
    phone: extractPhone(rawText),
    skills: extractSkills(rawText, lowerText),
    education: extractEducation(rawText, lowerText),
    experience: extractExperience(rawText, lowerText),
    rawText,
  }
}

const extractName = (lines, email = '') => {
  // Extract name from email (e.g., "subhanshi.a@hcltech.com" → "Subhanshi A")
  if (email) {
    const emailName = email.split('@')[0].split(/[._-]/).filter(Boolean)
    if (emailName.length >= 1) {
      const name = emailName.map(n => n.charAt(0).toUpperCase() + n.slice(1).toLowerCase()).join(' ')
      return name
    }
  }

  if (lines.length === 0) return ''

  // Avoid common job titles and org structure keywords
  const avoidKeywords = [
    'level', 'delivery', 'apps', 'engineering', 'architect', 'lead', 'manager', 'director',
    'associate', 'senior', 'junior', 'intern', 'analyst', 'engineer', 'developer',
    'department', 'team', 'group', 'division', 'business', 'operations', 'support',
  ]

  for (const line of lines.slice(0, 15)) {
    const words = line.split(/\s+/)
    const lowerLine = line.toLowerCase()

    // Skip if it looks like a title/org (has keywords or numbers)
    if (line.length > 50 || words.length > 5 || line.match(/\d{4,}/)) continue
    if (avoidKeywords.some(kw => lowerLine.includes(kw))) continue

    // Should have mostly capitalized words (names are capitalized)
    const capitalizedWords = words.filter(w => /^[A-Z]/.test(w)).length
    if (capitalizedWords >= words.length * 0.5 && words.length >= 2) {
      return line
    }
  }
  return ''
}

const extractEmail = (text) => {
  const matches = text.match(EMAIL_RE)
  return matches ? matches[0] : ''
}

const extractPhone = (text) => {
  const matches = text.match(PHONE_RE)
  return matches ? matches[0] : ''
}

const extractSkills = (rawText, lowerText) => {
  const skills = new Set()

  SKILLS_KEYWORDS.forEach((keyword) => {
    const regex = new RegExp(`\\b${keyword.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`, 'gi')
    if (regex.test(lowerText)) {
      skills.add(keyword.charAt(0).toUpperCase() + keyword.slice(1))
    }
  })

  findSectionContent(lowerText, SECTION_TITLES.skills).forEach((section) => {
    const words = section.toLowerCase().split(/[\s,•\-|/]+/).filter((w) => w.length > 2)
    words.forEach((word) => {
      if (SKILLS_KEYWORDS.includes(word)) {
        skills.add(word.charAt(0).toUpperCase() + word.slice(1))
      }
    })
  })

  return Array.from(skills).slice(0, 15)
}

const extractEducation = (rawText, lowerText) => {
  const education = []
  const sections = findSectionContent(lowerText, SECTION_TITLES.education)

  sections.forEach((section) => {
    const lines = section.split('\n').filter(Boolean)
    lines.forEach((line) => {
      DEGREE_KEYWORDS.forEach((degree) => {
        if (line.toLowerCase().includes(degree)) {
          education.push(line.substring(0, 100))
        }
      })
    })
  })

  return education.slice(0, 5)
}

const extractExperience = (rawText, lowerText) => {
  const experience = []
  const sections = findSectionContent(lowerText, SECTION_TITLES.experience)

  sections.forEach((section) => {
    const lines = section.split('\n').filter(Boolean)
    lines.slice(0, 10).forEach((line) => {
      if (line.length > 10 && line.length < 200) {
        experience.push(line.substring(0, 150))
      }
    })
  })

  return experience.slice(0, 5)
}

const findSectionContent = (lowerText, sectionTitles) => {
  const sections = []
  let currentPos = 0

  sectionTitles.forEach((title) => {
    const titlePattern = new RegExp(`\\b${title}\\b`, 'gi')
    let match
    while ((match = titlePattern.exec(lowerText)) !== null) {
      const startPos = match.index + match[0].length
      const endPos = findNextSectionStart(lowerText, startPos, sectionTitles)
      sections.push(lowerText.substring(startPos, endPos))
    }
  })

  return sections
}

const findNextSectionStart = (text, startPos, allTitles) => {
  let nextPos = text.length
  allTitles.forEach((title) => {
    const regex = new RegExp(`\\b${title}\\b`, 'gi')
    regex.lastIndex = startPos
    const match = regex.exec(text)
    if (match && match.index > startPos) {
      nextPos = Math.min(nextPos, match.index)
    }
  })
  return nextPos
}
