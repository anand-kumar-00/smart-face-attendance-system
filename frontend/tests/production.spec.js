import { test, expect } from '@playwright/test'
import { execFileSync } from 'node:child_process'

const viewports = [
  { name: 'mobile-320', width: 320, height: 568 },
  { name: 'mobile-375', width: 375, height: 812 },
  { name: 'mobile-390', width: 390, height: 844 },
  { name: 'mobile-430', width: 430, height: 932 },
  { name: 'tablet-768', width: 768, height: 1024 },
  { name: 'tablet-1024', width: 1024, height: 768 },
  { name: 'desktop-1280', width: 1280, height: 720 },
  { name: 'desktop-1440', width: 1440, height: 900 },
  { name: 'desktop-1920', width: 1920, height: 1080 },
]

let auth
let testAdminEmail
const testSignupEmails = []
const testAdminPassword = 'Secure-Browser-123!'
const backendPython = process.platform === 'win32'
  ? '../backend/venv/Scripts/python.exe'
  : '../backend/venv/bin/python'

test.beforeAll(async ({ request }) => {
  const suffix = `${Date.now()}${Math.floor(Math.random() * 1000)}`
  testAdminEmail = `browsercheck${suffix}@example.org`
  const python = `import os, bcrypt; from pymongo import MongoClient; from app.core.config import settings; db=MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=settings.mongodb_timeout_ms)[settings.mongodb_db_name]; db.users.insert_one({'id':'pwtest-${suffix}','name':'Browser Check','email':os.environ['PW_TEST_EMAIL'],'role':'admin','password_hash':bcrypt.hashpw(os.environ['PW_TEST_PASSWORD'].encode(),bcrypt.gensalt()).decode(),'token_version':0})`
  execFileSync(backendPython, ['-c', python], {
    cwd: '../backend',
    env: { ...process.env, PW_TEST_EMAIL: testAdminEmail, PW_TEST_PASSWORD: testAdminPassword },
    stdio: 'pipe',
  })
  const response = await request.post('http://127.0.0.1:8000/api/auth/login', {
    data: { email: testAdminEmail, password: testAdminPassword },
  })
  expect(response.ok(), `Test admin login failed (${response.status()}): ${await response.text()}`).toBeTruthy()
  auth = await response.json()
})

test.afterAll(() => {
  if (!testAdminEmail) return
  const python = `import os; from pymongo import MongoClient; from app.core.config import settings; MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=settings.mongodb_timeout_ms)[settings.mongodb_db_name].users.delete_one({'email':os.environ['PW_TEST_EMAIL']})`
  execFileSync(backendPython, ['-c', python], {
    cwd: '../backend',
    env: { ...process.env, PW_TEST_EMAIL: testAdminEmail },
    stdio: 'pipe',
  })
  for (const testSignupEmail of testSignupEmails) {
    const cleanupSignup = `import os; from pymongo import MongoClient; from app.core.config import settings; MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=settings.mongodb_timeout_ms)[settings.mongodb_db_name].users.delete_one({'email':os.environ['PW_TEST_EMAIL']})`
    execFileSync(backendPython, ['-c', cleanupSignup], {
      cwd: '../backend',
      env: { ...process.env, PW_TEST_EMAIL: testSignupEmail },
      stdio: 'pipe',
    })
  }
})

async function loginWithApi(page, legacy = null) {
  await page.addInitScript(({ token, user, legacyRecords }) => {
    window.localStorage.setItem('authToken', token)
    window.localStorage.setItem('authUser', JSON.stringify(user))
    if (legacyRecords) {
      window.localStorage.setItem('attendanceStudents', JSON.stringify(legacyRecords.students))
      window.localStorage.setItem('attendanceClasses', JSON.stringify(legacyRecords.classes))
      window.localStorage.setItem('attendanceSessions', JSON.stringify(legacyRecords.sessions))
    }
  }, { token: auth.access_token, user: auth.user, legacyRecords: legacy })
}

test('login page renders and protected routes redirect', async ({ page }) => {
  await page.goto('/login')
  await expect(page.getByRole('heading', { name: 'Smart Face Attendance' })).toBeVisible()
  await page.goto('/students')
  await expect(page).toHaveURL(/\/login$/)
})

for (const viewport of viewports) {
  test(`renders core pages at ${viewport.name}`, async ({ page }) => {
    await page.setViewportSize({ width: viewport.width, height: viewport.height })
    await loginWithApi(page)

    const consoleErrors = []
    const failedRequests = []
    page.on('console', (message) => {
      if (message.type() === 'error') consoleErrors.push(message.text())
    })
    page.on('requestfailed', (request) => {
      failedRequests.push(`${request.url()}: ${request.failure()?.errorText || 'request failed'}`)
    })

    for (const route of ['/', '/attendance', '/students', '/classes', '/reports', '/settings']) {
      await page.goto(route)
      await expect(page.locator('#root')).not.toBeEmpty()
      await page.waitForLoadState('networkidle')
      const overflow = await page.evaluate(() =>
        document.documentElement.scrollWidth > document.documentElement.clientWidth,
      )
      expect(overflow, `horizontal overflow on ${route}`).toBeFalsy()
      const brokenImages = await page.locator('img').evaluateAll((images) =>
        images.filter((image) => !image.complete || image.naturalWidth === 0).map((image) => image.src),
      )
      expect(brokenImages, `broken images on ${route}`).toEqual([])
      await page.screenshot({
        path: `test-results/${viewport.name}-${route === '/' ? 'dashboard' : route.slice(1)}.png`,
        fullPage: true,
      })
    }

    expect(consoleErrors).toEqual([])
    expect(failedRequests).toEqual([])
  })

}

test('unknown route shows the application 404 page', async ({ page }) => {
  await loginWithApi(page)
  await page.goto('/route-that-does-not-exist')
  await expect(page.getByText('The page you are looking for does not exist.')).toBeVisible()
})

test('mobile navigation opens and navigates to reports', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 })
  await loginWithApi(page)
  await page.goto('/')
  await page.getByRole('button', { name: 'Open navigation menu' }).click()
  await page.getByRole('link', { name: 'Reports' }).click()
  await expect(page).toHaveURL(/\/reports$/)
})

test('legacy browser data migrates once and persists after reload', async ({ page }) => {
  const suffix = Date.now()
  const classId = `legacy-class-${suffix}`
  const studentId = `legacy-student-${suffix}`
  const sessionId = `legacy-session-${suffix}`
  await loginWithApi(page, {
    classes: [
      { id: 'c1', name: 'Seed Class', teacherId: 't1', subjects: [], schedule: [] },
      { id: classId, name: 'Migrated Class', teacherId: '', subjects: ['Migrated Subject'], schedule: [] },
    ],
    students: [
      { id: 's1', studentCode: 'STU-001', name: 'Seed Student', email: 'seed@example.edu', classId: 'c1', rollNumber: 'SEED-1', registeredOn: '2026-01-01', attendance: {} },
      { id: studentId, studentCode: 'STU-900', name: 'Migrated Student', email: `migrated${suffix}@gmail.com`, classId, rollNumber: `MIG-${suffix}`, registeredOn: '2026-11-30', attendance: {}, faceRegistered: false },
    ],
    sessions: [
      { id: 'ss1', classId: 'c1', subject: 'Seed Subject', lecture: 'Seed lecture', date: '2026-01-01', startTime: '09:00', present: 1, late: 0, absent: 0, excused: 0 },
      { id: sessionId, classId, subject: 'Migrated Subject', lecture: 'Lecture 1', date: '2026-11-30', startTime: '09:00', present: 1, late: 0, absent: 0, excused: 0, records: [{ studentId, status: 'present' }] },
    ],
  })

  await page.goto('/classes')
  await expect(page.getByText('Migrated Class', { exact: true })).toBeVisible()
  await expect(page.getByText('Seed Class', { exact: true })).toHaveCount(0)
  await page.reload()
  await expect(page.getByText('Migrated Class', { exact: true })).toBeVisible()
  const migrationKeysRemain = await page.evaluate(() =>
    ['attendanceStudents', 'attendanceClasses', 'attendanceSessions'].some((key) => localStorage.getItem(key) !== null),
  )
  expect(migrationKeysRemain).toBeFalsy()

  const headers = { Authorization: `Bearer ${auth.access_token}` }
  await page.request.delete(`http://127.0.0.1:8000/api/attendance/students/${studentId}`, { headers })
  await page.request.delete(`http://127.0.0.1:8000/api/attendance/classes/${classId}`, { headers })
  await page.request.delete(`http://127.0.0.1:8000/api/attendance/sessions/${sessionId}`, { headers })
})

test('public signup always creates staff, never an administrator', async ({ request }) => {
  const email = `signup${Date.now()}@example.org`
  testSignupEmails.push(email)
  const response = await request.post('http://127.0.0.1:8000/api/auth/register', {
    data: { name: 'New Staff', email, password: 'Secure-Second-123!', role: 'admin' },
  })
  expect(response.status()).toBe(201)
  const result = await response.json()
  expect(result.user.role).toBe('staff')
})

test('signup form creates and signs in a staff account', async ({ page }) => {
  const email = `signupui${Date.now()}@example.org`
  testSignupEmails.push(email)
  await page.goto('/login')
  await page.getByRole('button', { name: 'Create a staff account' }).click()
  await page.locator('#login-name').fill('Signup User')
  await page.locator('#login-email').fill(email)
  await page.locator('#login-password').fill('Secure-UI-123!')
  await page.getByRole('button', { name: 'Create staff account' }).click()
  await expect(page).toHaveURL(/\/$/)
  const user = await page.evaluate(() => JSON.parse(localStorage.getItem('authUser')))
  expect(user.role).toBe('staff')
})

test('class CRUD UI works', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 720 })
  await loginWithApi(page)
  await page.goto('/classes')

  await page.getByRole('button', { name: 'Add class' }).click()
  await page.locator('#class-name').fill('Browser Test Class')
  await page.locator('#class-teacher-name').fill('Anand Teacher')
  await page.locator('#class-subjects').fill('Browser Test Subject')
  await page.getByRole('button', { name: 'Add class' }).last().click()
  await expect(page.getByText('Browser Test Class', { exact: true }).first()).toBeVisible()
  await expect(page.getByText('Anand Teacher', { exact: true })).toBeVisible()

  await page.getByRole('button', { name: 'Delete Browser Test Class' }).click()
  await page.getByRole('button', { name: 'Delete', exact: true }).click()
  await expect(page.getByText('Browser Test Class', { exact: true })).toBeHidden()
})
