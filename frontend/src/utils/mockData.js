// TEMPORARY sample data for Phase 2. Phase 4 replaces it with API calls.
import { daysAgoISO } from './format'

export const mockTeachers = [
  { id: 't1', name: 'Dr. Ayesha Khan' },
  { id: 't2', name: 'Mr. Imran Qadri' },
  { id: 't3', name: 'Ms. Sana Mir' },
]

export const mockClasses = [
  {
    id: 'c1',
    name: 'B.Tech CSE Semester 3',
    teacherId: 't1',
    subjects: ['Data Structures', 'Discrete Mathematics', 'Object-Oriented Programming'],
    schedule: [
      { day: 'Mon', start: '09:00', end: '10:00', subject: 'Data Structures' },
      { day: 'Tue', start: '10:00', end: '11:00', subject: 'Discrete Mathematics' },
      { day: 'Thu', start: '12:00', end: '13:00', subject: 'Object-Oriented Programming' },
    ],
  },
  {
    id: 'c2',
    name: 'B.Tech CSE Semester 5',
    teacherId: 't2',
    subjects: ['Database Management Systems', 'Operating Systems', 'Computer Networks'],
    schedule: [
      { day: 'Mon', start: '11:00', end: '12:00', subject: 'Database Management Systems' },
      { day: 'Wed', start: '09:00', end: '10:00', subject: 'Operating Systems' },
      { day: 'Fri', start: '13:00', end: '14:00', subject: 'Computer Networks' },
    ],
  },
  {
    id: 'c3',
    name: 'B.Tech CSE Semester 7',
    teacherId: 't3',
    subjects: ['Machine Learning', 'Web Technologies', 'Software Engineering'],
    schedule: [
      { day: 'Tue', start: '14:00', end: '15:00', subject: 'Machine Learning' },
      { day: 'Thu', start: '10:00', end: '11:00', subject: 'Web Technologies' },
    ],
  },
]

const LECTURES_CONDUCTED = {
  'Data Structures': 41,
  'Discrete Mathematics': 37,
  'Object-Oriented Programming': 33,
  'Database Management Systems': 39,
  'Operating Systems': 35,
  'Computer Networks': 31,
  'Machine Learning': 29,
  'Web Technologies': 27,
  'Software Engineering': 25,
}

function buildAttendance(attendedBySubject) {
  return Object.fromEntries(
    Object.entries(attendedBySubject).map(([subject, attended]) => [
      subject,
      { conducted: LECTURES_CONDUCTED[subject], attended },
    ]),
  )
}

export const mockStudents = [
  {
    id: 's1', studentCode: 'STU-001', name: 'Zoya Bhat', email: 'zoya.bhat@example.edu',
    classId: 'c1', rollNumber: 'BT-CSE-S3-001', registeredOn: daysAgoISO(95), faceRegistered: false,
    attendance: buildAttendance({
      'Data Structures': 38,
      'Discrete Mathematics': 35,
      'Object-Oriented Programming': 31,
    }),
  },
  {
    id: 's2', studentCode: 'STU-002', name: 'Mohammad Danish', email: 'mohammad.danish@example.edu',
    classId: 'c1', rollNumber: 'BT-CSE-S3-002', registeredOn: daysAgoISO(95), faceRegistered: false,
    attendance: buildAttendance({
      'Data Structures': 33,
      'Discrete Mathematics': 30,
      'Object-Oriented Programming': 27,
    }),
  },
  {
    id: 's3', studentCode: 'STU-003', name: 'Insha Rather', email: 'insha.rather@example.edu',
    classId: 'c1', rollNumber: 'BT-CSE-S3-003', registeredOn: daysAgoISO(60), faceRegistered: false,
    attendance: buildAttendance({
      'Data Structures': 28,
      'Discrete Mathematics': 24,
      'Object-Oriented Programming': 22,
    }),
  },
  {
    id: 's4', studentCode: 'STU-004', name: 'Faizan Lone', email: 'faizan.lone@example.edu',
    classId: 'c1', rollNumber: 'BT-CSE-S3-004', registeredOn: daysAgoISO(95), faceRegistered: false,
    attendance: buildAttendance({
      'Data Structures': 40,
      'Discrete Mathematics': 36,
      'Object-Oriented Programming': 32,
    }),
  },
  {
    id: 's5', studentCode: 'STU-005', name: 'Hiba Mir', email: 'hiba.mir@example.edu',
    classId: 'c2', rollNumber: 'BT-CSE-S5-001', registeredOn: daysAgoISO(120), faceRegistered: false,
    attendance: buildAttendance({
      'Database Management Systems': 36,
      'Operating Systems': 33,
      'Computer Networks': 29,
    }),
  },
  {
    id: 's6', studentCode: 'STU-006', name: 'Adil Wani', email: 'adil.wani@example.edu',
    classId: 'c2', rollNumber: 'BT-CSE-S5-002', registeredOn: daysAgoISO(120), faceRegistered: false,
    attendance: buildAttendance({
      'Database Management Systems': 30,
      'Operating Systems': 25,
      'Computer Networks': 24,
    }),
  },
  {
    id: 's7', studentCode: 'STU-007', name: 'Rubina Dar', email: 'rubina.dar@example.edu',
    classId: 'c2', rollNumber: 'BT-CSE-S5-003', registeredOn: daysAgoISO(45), faceRegistered: false,
    attendance: buildAttendance({
      'Database Management Systems': 37,
      'Operating Systems': 34,
      'Computer Networks': 30,
    }),
  },
  {
    id: 's8', studentCode: 'STU-008', name: 'Umar Farooq', email: 'umar.farooq@example.edu',
    classId: 'c3', rollNumber: 'BT-CSE-S7-001', registeredOn: daysAgoISO(80), faceRegistered: false,
    attendance: buildAttendance({
      'Machine Learning': 27,
      'Web Technologies': 25,
      'Software Engineering': 23,
    }),
  },
  {
    id: 's9', studentCode: 'STU-009', name: 'Sabiha Ahmad', email: 'sabiha.ahmad@example.edu',
    classId: 'c3', rollNumber: 'BT-CSE-S7-002', registeredOn: daysAgoISO(80), faceRegistered: false,
    attendance: buildAttendance({
      'Machine Learning': 22,
      'Web Technologies': 20,
      'Software Engineering': 17,
    }),
  },
  {
    id: 's10', studentCode: 'STU-010', name: 'Tariq Shah', email: 'tariq.shah@example.edu',
    classId: 'c3', rollNumber: 'BT-CSE-S7-003', registeredOn: daysAgoISO(30), faceRegistered: false,
    attendance: buildAttendance({
      'Machine Learning': 20,
      'Web Technologies': 17,
      'Software Engineering': 15,
    }),
  },
]

// [daysAgo, classId, subject, lecture, startTime, present, late, absent, excused]
const sessionRows = [
  [0, 'c1', 'Data Structures', 'Lecture 41', '09:00', 3, 1, 0, 0],
  [0, 'c2', 'Database Management Systems', 'Lecture 39', '11:00', 2, 0, 1, 0],
  [1, 'c1', 'Discrete Mathematics', 'Lecture 37', '10:00', 3, 0, 1, 0],
  [1, 'c3', 'Machine Learning', 'Lecture 29', '14:00', 3, 0, 0, 0],
  [2, 'c2', 'Operating Systems', 'Lecture 35', '09:00', 2, 1, 0, 0],
  [2, 'c1', 'Object-Oriented Programming', 'Lecture 33', '12:00', 4, 0, 0, 0],
  [3, 'c3', 'Web Technologies', 'Lecture 27', '10:00', 2, 0, 1, 0],
  [4, 'c1', 'Data Structures', 'Lecture 40', '09:00', 3, 0, 0, 1],
  [5, 'c2', 'Computer Networks', 'Lecture 31', '13:00', 3, 0, 0, 0],
  [6, 'c1', 'Discrete Mathematics', 'Lecture 36', '10:00', 2, 1, 1, 0],
]

export const mockSessions = sessionRows.map(
  ([daysAgo, classId, subject, lecture, startTime, present, late, absent, excused], index) => ({
    id: `ss${index + 1}`,
    classId,
    subject,
    lecture,
    date: daysAgoISO(daysAgo),
    startTime,
    present,
    late,
    absent,
    excused,
  }),
)
