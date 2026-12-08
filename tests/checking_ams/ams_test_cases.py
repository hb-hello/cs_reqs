from pprint import pprint  ## for printing witness dictionary
from collections import namedtuple

## a course taken, e.g., Taken('AMS 301', 3, 'A', (2024, 2), 'SB')
Taken = namedtuple('Taken', ['id', 'credits', 'grade', 'when', 'where'])


def test_0():  ## full AMS transcript, all reqs satisfied
  taken_ids = {
               # calculus and linear algebra
               'AMS 151', 'AMS 161', 'AMS 210', 'AMS 261',
               # computing
               'AMS 325', 'CSE 114', 'CSE 101', 'ESG 111',
               # core 3(a), 3(b), 3(c)
               'AMS 301', 'AMS 310', 'AMS 315',
               # electives
               'AMS 303', 'AMS 311', 'AMS 326', 'AMS 341', 'AMS 342', 'AMS 355',
               # writing
               'AMS 300'}
  taken = {Taken(cid, 4, 'A', (2024,2), 'SB') for cid in taken_ids}

  checked = {
      'calc': (True, ['AMS 151', 'AMS 161']),
      'alg': (True, ['AMS 210']),
      'calc_iii': (True, ['AMS 261']),
      'computing': (True, ['AMS 325']),
      '3(a)': (True, ['AMS 301']),
      '3(b)': (True, ['AMS 310']),
      '3(c)': (True, ['AMS 315']),
      '3(d)': (True,
               ['AMS 303', 'AMS 311', 'AMS 326', 'AMS 341', 'AMS 342',
                'AMS 355']),
      'writing': (True, ['AMS 300']),
      'degree': (True, [])
  }

  return taken, checked

def test_01(): ## calc sequence removed -> calc fails
  taken, checked = test_0()

  taken -= {c for c in taken if c.id in {'AMS 151', 'AMS 161'}}

  checked['calc'] = (False, ['Need AMS 151+161, MAT 125+126+127, or MAT 131+132'])
  checked['degree'] = (False, [])

  return taken, checked
  

def test_02(): ## only half the sequence -> calc still fails
  taken, checked = test_01()

  taken |= {Taken('AMS 151', 3, 'A', (2024,2), 'SB')}


  return taken, checked


def test_03(): ## AP calc credit, recorded with 0 credits -> still satisfies calc
  taken, checked = test_0()

  taken -= {c for c in taken if c.id == 'AMS 161'}
  taken |= {Taken('AMS 161', 0, 'A', (2022,4), 'AP')}

  return taken, checked


## AP calc credit recorded with grade P instead of a letter grade.
### Bulletin: courses for req 1-3 "must be taken for a letter grade and passed
### with a grade of C or higher". The checker only accepts A..C, so AP credit
### recorded as P fails calc. Open question: how should AP grades be recorded?
def test_04():
  taken, checked = test_03()

  taken -= {c for c in taken if c.id == 'AMS 161'}
  taken |= {Taken('AMS 161', 0, 'P', (2022,4), 'AP')}

  checked['calc'] = (False, ['Need AMS 151+161, MAT 125+126+127, or MAT 131+132'])
  checked['degree'] = (False, [])

  return taken, checked


## electives transferred from another school -> still count.
### The AMS checker ignores the `where` field entirely. The CSE version has a
### residency rule (credits_at_SB).
def test_05():
  taken, checked = test_0()

  taken -= {c for c in taken if c.id in {'AMS 341', 'AMS 342'}}
  taken |= {Taken(cid, 4, 'A', (2023,4), 'TR') for cid in {'AMS 341', 'AMS 342'}}

  return taken, checked


def test_06(): ## MAT 211 instead of AMS 210 -> linear algebra still satisfied
  taken, checked = test_0()

  taken -= {c for c in taken if c.id == 'AMS 210'}
  taken |= {Taken('MAT 211', 4, 'A', (2024,2), 'SB')}

  checked['alg'] = (True, ['MAT 211'])

  return taken, checked


def test_07(): ## no WRTD course -> writing fails
  taken, checked = test_0()

  taken -= {c for c in taken if c.id == 'AMS 300'}

  checked['writing'] = (False, ['Need WRTD course (e.g., AMS 300)'])
  checked['degree'] = (False, [])

  return taken, checked



def test_08(): ## AMS 311 instead of AMS 310 for 3(b) -> AMS 311 moves out of the electives
  taken, checked = test_0()

  taken -= {c for c in taken if c.id == 'AMS 310'}

  checked['3(b)'] = (True, ['AMS 311'])
  checked['3(d)'] = (True, ['AMS 303', 'AMS 326', 'AMS 341', 'AMS 342',
                            'AMS 355'])

  return taken, checked
