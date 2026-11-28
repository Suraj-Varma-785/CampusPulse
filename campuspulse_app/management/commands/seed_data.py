"""
CampusPulse - Seed Database Command
Populates realistic demonstration data matching seed.sql with password 'Password123!'
"""

from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from campuspulse_app.models import (
    User, Department, Category, Event, EventFAQ, EventRSVP, EventBookmark,
    AttendanceSession, AttendanceRecord, EventPhoto, EventRetrospective,
    OrganizerCredit, Review, EventProposal, ProposalComment, EventMessage,
    AttendanceCertificate, Notification, EventReport
)
from campuspulse_app.services.certificate_generator import CertificateService

class Command(BaseCommand):
    help = 'Seeds the database with realistic demo accounts, categories, and campus events'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Seeding CampusPulse database..."))

        # 1. Categories
        categories_data = [
            {'id': 1, 'slug': 'technical', 'name': 'Technical & Coding', 'icon': 'code', 'description': 'Coding competitions, hack nights, and tech symposiums', 'color': '#4f46e5', 'display_order': 1},
            {'id': 2, 'slug': 'hackathon', 'name': 'Hackathons', 'icon': 'terminal', 'description': 'Multi-day sprint hackathons, prototype builds, and design jams', 'color': '#7c3aed', 'display_order': 2},
            {'id': 3, 'slug': 'cultural', 'name': 'Cultural & Arts', 'icon': 'music', 'description': 'Musical concerts, dance festivals, theater, and arts showcases', 'color': '#db2777', 'display_order': 3},
            {'id': 4, 'slug': 'workshop', 'name': 'Hands-on Workshops', 'icon': 'tool', 'description': 'Interactive skill-building labs, maker sessions, and masterclasses', 'color': '#0284c7', 'display_order': 4},
            {'id': 5, 'slug': 'seminar', 'name': 'Seminars & Talks', 'icon': 'book-open', 'description': 'Guest speaker lectures, research colloquiums, and panel discussions', 'color': '#059669', 'display_order': 5},
            {'id': 6, 'slug': 'sports', 'name': 'Sports & Fitness', 'icon': 'activity', 'description': 'Inter-department leagues, esports tournaments, and athletic meets', 'color': '#ea580c', 'display_order': 6},
        ]

        cats = {}
        for c in categories_data:
            cat, _ = Category.objects.update_or_create(
                slug=c['slug'],
                defaults=c
            )
            cats[c['slug']] = cat

        self.stdout.write(self.style.SUCCESS(f"Loaded {len(cats)} categories."))

        # 2. Users (Password: Password123!)
        users_data = [
            # Platform Admin
            {
                'email': 'admin@campus.edu',
                'full_name': 'CampusPulse Administrator',
                'role': 'ADMIN',
                'department': 'Central Administration',
                'interests': [],
                'is_staff': True,
                'is_superuser': True,
            },
            # Head of Department (HOD)
            {
                'email': 'hod.cse@campus.edu',
                'full_name': 'Prof. Robert Davis',
                'role': 'HOD',
                'department': 'Computer Science & Engineering',
                'interests': ['technical', 'seminar'],
                'is_staff': False,
            },
            # Event Coordinator
            {
                'email': 'coordinator@campus.edu',
                'full_name': 'Prof. Anita Sharma',
                'role': 'EVENT_COORDINATOR',
                'department': 'Computer Science & Engineering',
                'interests': ['technical', 'hackathon', 'workshop'],
                'is_staff': False,
            },
            # Event Managers
            {
                'email': 'manager@campus.edu',
                'full_name': 'Dr. Sarah Jenkins',
                'role': 'EVENT_MANAGER',
                'department': 'Computer Science & Engineering',
                'interests': ['technical', 'hackathon', 'seminar'],
                'is_staff': True,
                'is_superuser': True,
            },
            {
                'email': 'manager2@campus.edu',
                'full_name': 'Marcus Vance',
                'role': 'EVENT_MANAGER',
                'department': 'Student Activities Board',
                'interests': ['cultural', 'sports', 'workshop'],
                'is_staff': True,
            },
            # Students
            {
                'email': 'student@campus.edu',
                'full_name': 'Alex Rivera',
                'role': 'STUDENT',
                'student_id': 'CS-2023-042',
                'department': 'Computer Science',
                'year_of_study': 3,
                'interests': ['technical', 'hackathon', 'workshop'],
            },
            {
                'email': 'maya@campus.edu',
                'full_name': 'Maya Chen',
                'role': 'STUDENT',
                'student_id': 'ME-2024-019',
                'department': 'Mechanical Engineering',
                'year_of_study': 2,
                'interests': ['cultural', 'workshop', 'sports'],
            },
            {
                'email': 'liam@campus.edu',
                'full_name': 'Liam Patel',
                'role': 'STUDENT',
                'student_id': 'EE-2023-088',
                'department': 'Electrical Engineering',
                'year_of_study': 3,
                'interests': ['technical', 'seminar'],
            },
            {
                'email': 'zoe@campus.edu',
                'full_name': 'Zoe Washington',
                'role': 'STUDENT',
                'student_id': 'DS-2025-102',
                'department': 'Data Science',
                'year_of_study': 1,
                'interests': ['hackathon', 'technical', 'workshop'],
            },
            {
                'email': 'ethan@campus.edu',
                'full_name': 'Ethan Brooks',
                'role': 'STUDENT',
                'student_id': 'CS-2024-055',
                'department': 'Computer Science',
                'year_of_study': 2,
                'interests': ['technical', 'hackathon'],
            },
            {
                'email': 'ananya@campus.edu',
                'full_name': 'Ananya Sharma',
                'role': 'STUDENT',
                'student_id': 'BA-2023-012',
                'department': 'Business Administration',
                'year_of_study': 3,
                'interests': ['cultural', 'seminar'],
            },
            {
                'email': 'noah@campus.edu',
                'full_name': 'Noah Kim',
                'role': 'STUDENT',
                'student_id': 'CS-2025-077',
                'department': 'Computer Science',
                'year_of_study': 1,
                'interests': ['technical', 'sports'],
            },
            {
                'email': 'chloe@campus.edu',
                'full_name': 'Chloe Dubois',
                'role': 'STUDENT',
                'student_id': 'Bio-2024-034',
                'department': 'Biotechnology',
                'year_of_study': 2,
                'interests': ['workshop', 'seminar'],
            },
            {
                'email': 'daniel@campus.edu',
                'full_name': 'Daniel Garcia',
                'role': 'STUDENT',
                'student_id': 'CS-2023-091',
                'department': 'Computer Science',
                'year_of_study': 3,
                'interests': ['technical', 'hackathon'],
            },
            {
                'email': 'priya@campus.edu',
                'full_name': 'Priya Raman',
                'role': 'STUDENT',
                'student_id': 'EE-2024-061',
                'department': 'Electrical Engineering',
                'year_of_study': 2,
                'interests': ['workshop', 'cultural'],
            },
        ]

        users = {}
        for u in users_data:
            user = User.objects.filter(email=u['email']).first()
            if not user:
                user = User.objects.create_user(
                    username=u['email'],
                    email=u['email'],
                    password='Password123!',
                    full_name=u['full_name'],
                    role=u['role'],
                    student_id=u.get('student_id'),
                    department=u.get('department'),
                    year_of_study=u.get('year_of_study'),
                    interests=u.get('interests', []),
                    is_staff=u.get('is_staff', False),
                    is_superuser=u.get('is_superuser', False),
                )
            else:
                user.set_password('Password123!')
                user.full_name = u['full_name']
                user.role = u['role']
                user.student_id = u.get('student_id')
                user.department = u.get('department')
                user.year_of_study = u.get('year_of_study')
                user.interests = u.get('interests', [])
                if u.get('is_staff'):
                    user.is_staff = True
                if u.get('is_superuser'):
                    user.is_superuser = True
                user.save()
            users[u['email']] = user

        self.stdout.write(self.style.SUCCESS(f"Loaded {len(users)} users."))

        # 2b. Departments
        hod_cse = users.get('hod.cse@campus.edu')
        dept_cse, _ = Department.objects.get_or_create(
            code='CSE',
            defaults={
                'name': 'Computer Science & Engineering',
                'description': 'Department of Computer Science & Engineering',
                'hod': hod_cse
            }
        )
        if not dept_cse.hod and hod_cse:
            dept_cse.hod = hod_cse
            dept_cse.save()

        dept_mech, _ = Department.objects.get_or_create(
            code='MECH',
            defaults={
                'name': 'Mechanical Engineering',
                'description': 'Department of Mechanical Engineering'
            }
        )
        dept_eee, _ = Department.objects.get_or_create(
            code='EEE',
            defaults={
                'name': 'Electrical & Electronics Engineering',
                'description': 'Department of Electrical & Electronics Engineering'
            }
        )
        dept_sac, _ = Department.objects.get_or_create(
            code='SAC',
            defaults={
                'name': 'Student Activities & Cultural Council',
                'description': 'Campus-wide Student Life and Cultural Affairs'
            }
        )

        coord = users.get('coordinator@campus.edu')
        if coord:
            coord.department_ref = dept_cse
            coord.save()

        # 3. Events
        now = timezone.now()
        manager1 = users['manager@campus.edu']
        manager2 = users['manager2@campus.edu']

        # Event 1: Completed event with attendance history (for Excel export & retrospective testing)
        e1, _ = Event.objects.update_or_create(
            slug='campus-tech-summit-2026',
            defaults={
                'manager': manager1,
                'category': cats['technical'],
                'title': 'Campus Tech Summit 2026: Generative AI & Cloud Architecture',
                'summary': 'A high-impact symposium featuring senior engineers discussing LLM deployment, multi-agent frameworks, and vector search scalability.',
                'description': 'The Annual Campus Tech Summit brings together student innovators, researchers, and distinguished industry practitioners. This year we delve into end-to-end Generative AI infrastructure, modern vector databases, distributed training, and cost-efficient cloud inference pipelines. Attendees participate in interactive architecture tear-downs, lightning keynotes, and a networking mixer with research lab leads.',
                'venue': 'Grand University Auditorium (Hall A)',
                'map_link': 'https://maps.google.com/?q=Campus+Grand+Auditorium',
                'start_time': now - timedelta(days=5, hours=4),
                'end_time': now - timedelta(days=5),
                'registration_deadline': now - timedelta(days=6),
                'capacity': 60,
                'eligibility': 'Open to all Engineering & Science students',
                'required_materials': 'Laptop recommended for architecture teardowns, student ID badge for entry',
                'status': 'COMPLETED',
                'tags': 'ai,cloud,architecture,engineering,networking'
            }
        )

        # Event 2: Upcoming flagship hackathon (happening in next 4 days)
        e2, _ = Event.objects.update_or_create(
            slug='hackpulse-2026-national-hackathon',
            defaults={
                'manager': manager1,
                'category': cats['hackathon'],
                'title': 'HackPulse 2026: 36-Hour National Collegiate Hackathon',
                'summary': 'Join 150+ student developers, designers, and domain thinkers building rapid prototypes in healthtech, sustainability, and autonomous agents for $10,000 in prizes.',
                'description': 'HackPulse 2026 is our flagship weekend hackathon! Form teams of up to 4 members or join our pre-event matchmaking session. You will receive 36 hours of dedicated lab access, high-speed fiber internet, gourmet catering, hardware loan kits (Arduino, Raspberry Pi, ESP32), and mentorship from veteran tech leads. Final submissions will be evaluated live by our panel of venture judges and faculty leads.',
                'venue': 'Student Innovation Center & Maker Labs',
                'map_link': 'https://maps.google.com/?q=Innovation+Center',
                'start_time': now + timedelta(days=4, hours=2),
                'end_time': now + timedelta(days=5, hours=14),
                'registration_deadline': now + timedelta(days=3),
                'capacity': 150,
                'eligibility': 'Enrolled undergraduate and graduate students with valid university ID',
                'required_materials': 'Personal laptop, charger, sleeping gear if staying overnight, hardware accessories',
                'status': 'PUBLISHED',
                'tags': 'hackathon,coding,innovation,prototyping,ai,prizes'
            }
        )

        # Event 3: Upcoming workshop (happening in next 8 days)
        e3, _ = Event.objects.update_or_create(
            slug='hands-on-micro-robots-workshop',
            defaults={
                'manager': manager1,
                'category': cats['workshop'],
                'title': 'Hands-on Workshop: Building Autonomous Micro-Robots',
                'summary': 'Learn embedded C++, sensor fusion, and PID control algorithms while assembling your own autonomous obstacle-avoiding rover in this 3-hour maker workshop.',
                'description': 'Designed for beginners and intermediate robotics enthusiasts, this hands-on workshop covers micro-controller architecture, ultrasonic sensor integration, motor driver PWM control, and feedback loops. All physical components are provided during the session. By the end of the lab, your rover will navigate an unknown maze autonomously.',
                'venue': 'Engineering Building 3, Mechatronics Lab 104',
                'map_link': 'https://maps.google.com/?q=Mechatronics+Lab',
                'start_time': now + timedelta(days=8, hours=3),
                'end_time': now + timedelta(days=8, hours=6),
                'registration_deadline': now + timedelta(days=7),
                'capacity': 40,
                'eligibility': 'Open to all departments; 1st & 2nd year students strongly encouraged',
                'required_materials': 'Standard USB-A or USB-C compatible laptop with VS Code or Arduino IDE installed',
                'status': 'PUBLISHED',
                'tags': 'robotics,iot,embedded,hardware,workshop'
            }
        )

        # Event 4: Upcoming cultural showcase (happening in next 12 days)
        e4, _ = Event.objects.update_or_create(
            slug='spring-symphony-indie-showcase-2026',
            defaults={
                'manager': manager2,
                'category': cats['cultural'],
                'title': 'Spring Symphony & Indie Band Showcase 2026',
                'summary': 'An electrifying evening of university orchestral compositions, classical fusion, and headline performances from the campus indie band collective.',
                'description': 'Celebrate the arts under the stars! The annual Spring Symphony features 45 student musicians performing classical reinterpretations, followed by an energetic 90-minute indie rock and jazz set. Food trucks, student art pop-up galleries, and acoustic lounge seating will be open throughout the amphitheater.',
                'venue': 'Open Air Campus Amphitheater',
                'map_link': 'https://maps.google.com/?q=Campus+Amphitheater',
                'start_time': now + timedelta(days=12, hours=6),
                'end_time': now + timedelta(days=12, hours=10),
                'registration_deadline': now + timedelta(days=11),
                'capacity': 300,
                'eligibility': 'Open to all students, staff, and alumni',
                'required_materials': 'Student ID card for entrance gate verification',
                'status': 'PUBLISHED',
                'tags': 'music,cultural,arts,concert,bands,festival'
            }
        )

        # Event 5: Seminar (happening in next 18 days)
        e5, _ = Event.objects.update_or_create(
            slug='quantum-computing-cryptography-seminar',
            defaults={
                'manager': manager1,
                'category': cats['seminar'],
                'title': 'Quantum Computing & Post-Quantum Cryptography Seminar',
                'summary': 'Explore qubit coherence, Shor\'s algorithm impact on RSA, and lattice-based post-quantum key encapsulation with visiting research scientist Dr. Elena Vance.',
                'description': 'As quantum hardware approaches practical supremacy, traditional public-key encryption faces imminent obsolescence. In this colloquium, Dr. Vance walks through lattice-based cryptographic primitives, NIST post-quantum standardization candidates, and quantum circuit simulation frameworks in Python.',
                'venue': 'Science Block Lecture Hall C',
                'map_link': 'https://maps.google.com/?q=Lecture+Hall+C',
                'start_time': now + timedelta(days=18, hours=4),
                'end_time': now + timedelta(days=18, hours=6),
                'registration_deadline': now + timedelta(days=17),
                'capacity': 80,
                'eligibility': 'Open to 2nd, 3rd, and 4th year students, and graduate researchers',
                'required_materials': 'Notepad or tablet for note-taking',
                'status': 'PUBLISHED',
                'tags': 'quantum,cryptography,security,seminar,research'
            }
        )

        # Event 6: Sports Tournament (happening in next 22 days)
        e6, _ = Event.objects.update_or_create(
            slug='inter-department-badminton-tournament-2026',
            defaults={
                'manager': manager2,
                'category': cats['sports'],
                'title': 'Inter-Department Badminton & Table Tennis Tournament 2026',
                'summary': 'Compete for departmental glory across singles, doubles, and mixed-doubles brackets in our weekend campus racket sports championship.',
                'description': 'The annual Inter-Department tournament features round-robin qualifying stages followed by single-elimination medal brackets. Trophies and departmental points awarded for 1st, 2nd, and 3rd place finishes. Certified campus referees will officiate all matches. Refreshments and hydration stations provided.',
                'venue': 'Campus Sports Complex, Indoor Courts 1-4',
                'map_link': 'https://maps.google.com/?q=Campus+Sports+Complex',
                'start_time': now + timedelta(days=22, hours=2),
                'end_time': now + timedelta(days=23, hours=8),
                'registration_deadline': now + timedelta(days=20),
                'capacity': 100,
                'eligibility': 'All currently enrolled students in good academic standing',
                'required_materials': 'Non-marking indoor court shoes and athletic gear; rackets can be checked out if needed',
                'status': 'PUBLISHED',
                'tags': 'sports,fitness,badminton,tournament,athletics'
            }
        )

        # Event 7: Draft event
        e7, _ = Event.objects.update_or_create(
            slug='cybersecurity-ctf-spring-qualifier',
            defaults={
                'manager': manager1,
                'category': cats['technical'],
                'title': 'Cybersecurity Capture The Flag (CTF) Spring Qualifier',
                'summary': 'Solve real-world web exploitation, binary reverse engineering, forensics, and cryptography challenges in this 6-hour sprint CTF.',
                'description': 'Test your penetration testing and defensive skills across realistic challenge categories. Top 5 solo hackers and top 3 teams will advance directly to the Statewide Collegiate Cyber League finals. Challenge environments deployed dynamically on cloud containers.',
                'venue': 'Cyber Labs 201 & Virtual Range',
                'map_link': 'https://maps.google.com/?q=Cyber+Labs',
                'start_time': now + timedelta(days=28, hours=4),
                'end_time': now + timedelta(days=28, hours=10),
                'registration_deadline': now + timedelta(days=27),
                'capacity': 50,
                'eligibility': 'Open to all students; familiarity with Linux terminal recommended',
                'required_materials': 'Laptop with Kali Linux or virtualization tools installed',
                'status': 'DRAFT',
                'tags': 'security,ctf,cybersecurity,hacking,linux'
            }
        )

        # Historical completed events 8 & 9 (to ensure N >= 3 for statistical prediction engine!)
        e8, _ = Event.objects.update_or_create(
            slug='winter-ai-hackfest-2025',
            defaults={
                'manager': manager1,
                'category': cats['hackathon'],
                'title': 'Winter AI Hackfest 2025',
                'summary': 'A 24-hour sprint build focused on local LLMs and computer vision solutions.',
                'description': 'Students gathered for 24 hours of non-stop hacking and prototype demos.',
                'venue': 'Engineering Innovation Center',
                'start_time': now - timedelta(days=25, hours=24),
                'end_time': now - timedelta(days=24),
                'registration_deadline': now - timedelta(days=26),
                'capacity': 80,
                'status': 'COMPLETED',
                'tags': 'hackathon,ai,coding'
            }
        )

        e9, _ = Event.objects.update_or_create(
            slug='fall-robotics-symposium-2025',
            defaults={
                'manager': manager1,
                'category': cats['technical'],
                'title': 'Fall Robotics & Automation Symposium',
                'summary': 'Annual research showcase of autonomous navigation and industrial robotic arms.',
                'description': 'Distinguished faculty and student researchers presented papers and live demos.',
                'venue': 'Auditorium Hall B',
                'start_time': now - timedelta(days=40, hours=5),
                'end_time': now - timedelta(days=40),
                'registration_deadline': now - timedelta(days=42),
                'capacity': 50,
                'status': 'COMPLETED',
                'tags': 'robotics,engineering,seminar'
            }
        )

        # 4. FAQs for Event 1 & Event 2
        faqs_data = [
            (e1, 'Will food or refreshments be provided during the summit?', 'Yes! Coffee, tea, and breakfast pastries will be available during morning registration, followed by a buffet lunch during the networking mixer.', 1),
            (e1, 'Do I need prior experience with LLMs to attend?', 'Foundational Python programming knowledge is helpful, but the morning keynotes and architectural teardowns are structured to be accessible to curious students at all levels.', 2),
            (e1, 'Will session slides and architecture diagrams be shared?', 'Yes, verified attendees will receive digital access to all slide decks, sample code repos, and speaker notes within 48 hours after the summit.', 3),
            (e2, 'Can I participate if I don\'t have a team yet?', 'Absolutely! We host a pre-hackathon team matchmaking channel and an on-site mixer before the opening keynote where you can join forces with fellow developers.', 1),
            (e2, 'Are hardware kits provided for IoT and autonomous agent hacks?', 'Yes! We have 40+ hardware loaner kits including Raspberry Pi 4s, ESP32 boards, ultrasonic sensors, and motor shields available at the Maker Desk.', 2),
            (e2, 'What are the judging criteria?', 'Projects are evaluated on technical complexity (30%), originality of concept (25%), practical impact & usability (25%), and pitch demo clarity (20%).', 3),
        ]

        for ev, q, a, o in faqs_data:
            EventFAQ.objects.update_or_create(
                event=ev,
                question=q,
                defaults={'answer': a, 'display_order': o}
            )

        # 5. Organizer Credits
        credits_data = [
            (e1, 'Dr. Sarah Jenkins', 'Faculty Lead & Chair', 'Curated the keynote speaker roster and coordinated laboratory demo environments.', 'https://campus.edu/faculty/sjenkins', 1),
            (e1, 'Alex Rivera', 'Student Technical Lead', 'Supervised cloud infrastructure and designed interactive workshop tear-down labs.', 'https://github.com/alexrivera-demo', 2),
            (e1, 'Priya Raman', 'Logistics Coordinator', 'Managed venue audio-visual routing, catering logistics, and attendee registration desks.', None, 3),
            (e2, 'Marcus Vance', 'Director of Operations', 'Secured sponsor partnerships, managed catering supply chain, and coordinated judge review panels.', None, 1),
            (e2, 'Zoe Washington', 'Hacker Experience Lead', 'Organized team matchmaking and moderated mentor roundtables.', 'https://github.com/zoew-demo', 2),
        ]

        for ev, n, r, c, pl, o in credits_data:
            OrganizerCredit.objects.update_or_create(
                event=ev,
                name=n,
                defaults={'role': r, 'contribution': c, 'public_link': pl, 'display_order': o}
            )

        # 6. RSVPs & Attendance Records for Event 1 (Completed Event)
        # Create an attendance session for Event 1
        sess1, _ = AttendanceSession.objects.update_or_create(
            event=e1,
            defaults={
                'manager': manager1,
                'status': 'STOPPED',
                'session_secret': '7f8a9b0c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a',
                'stopped_at': now - timedelta(days=5),
            }
        )

        # Students attending Event 1
        all_students = [
            users['student@campus.edu'], users['maya@campus.edu'], users['liam@campus.edu'],
            users['zoe@campus.edu'], users['ethan@campus.edu'], users['ananya@campus.edu'],
            users['noah@campus.edu'], users['chloe@campus.edu'], users['daniel@campus.edu'],
            users['priya@campus.edu']
        ]

        for st in all_students:
            EventRSVP.objects.update_or_create(
                event=e1,
                student=st,
                defaults={'status': 'REGISTERED', 'registered_at': now - timedelta(days=12)}
            )

        # 8 checked in, 2 absent
        for idx, st in enumerate(all_students[:8]):
            AttendanceRecord.objects.update_or_create(
                event=e1,
                student=st,
                defaults={
                    'session': sess1,
                    'method': 'QR_SCAN' if idx % 2 == 0 else 'MANUAL_CODE',
                    'verified_at': now - timedelta(days=5, hours=3, minutes=10 * idx),
                    'ip_address': '127.0.0.1'
                }
            )

        # Seed historical attendees for Event 8 & 9 (for statistics)
        for st in all_students[:6]:
            EventRSVP.objects.get_or_create(event=e8, student=st, defaults={'status': 'REGISTERED'})
            AttendanceRecord.objects.get_or_create(
                event=e8, student=st,
                defaults={'session': sess1, 'method': 'QR_SCAN', 'verified_at': now - timedelta(days=24)}
            )

            EventRSVP.objects.get_or_create(event=e9, student=st, defaults={'status': 'REGISTERED'})
            AttendanceRecord.objects.get_or_create(
                event=e9, student=st,
                defaults={'session': sess1, 'method': 'QR_SCAN', 'verified_at': now - timedelta(days=40)}
            )

        # RSVPs for upcoming events (Event 2 & 3)
        for st in all_students[:5]:
            EventRSVP.objects.update_or_create(
                event=e2,
                student=st,
                defaults={'status': 'REGISTERED', 'registered_at': now - timedelta(days=2)}
            )

        for st in all_students[2:6]:
            EventRSVP.objects.update_or_create(
                event=e3,
                student=st,
                defaults={'status': 'REGISTERED', 'registered_at': now - timedelta(days=1)}
            )

        # 7. Student Reviews for Event 1
        Review.objects.update_or_create(
            event=e1,
            student=users['student@campus.edu'],
            defaults={
                'rating': 5,
                'feedback': 'The cloud architecture teardown was easily one of the best technical workshops on campus this semester. The real-world latency benchmarks and vector database trade-offs were eye-opening!',
                'manager_response': 'Thank you Alex! Glad the vector search deployment demo was valuable. We plan to host a follow-up hands-on lab next month.',
                'responded_at': now - timedelta(days=4)
            }
        )

        Review.objects.update_or_create(
            event=e1,
            student=users['maya@campus.edu'],
            defaults={
                'rating': 5,
                'feedback': 'Incredible guest speakers and great networking mixer. The 10-second rotating QR attendance scanner made checking in so fast and effortless.',
                'manager_response': 'Much appreciated Maya! Kudos to our student technical volunteers for running the check-in gates smoothly.',
                'responded_at': now - timedelta(days=4)
            }
        )

        # 8. Retrospective for Event 1
        EventRetrospective.objects.update_or_create(
            event=e1,
            defaults={
                'manager': manager1,
                'overview': 'The Campus Tech Summit 2026 convened over 45 students, faculty researchers, and industry leaders for an intensive exploration of modern cloud-scale generative AI pipelines. Attendee engagement remained consistently high throughout the four-hour agenda.',
                'outcomes': 'Key deliverables included two open-source demonstration repositories, three collaborative student project proposals with visiting researchers, and a 80% confirmed turnout rate among registered participants.',
                'what_went_well': '• Speaker keynotes were well-paced and provoked active Q&A discussion.\n• Rotating QR check-in gates achieved zero bottleneck lines.\n• Lab teardown materials were delivered seamlessly with no WiFi drops.',
                'challenges': '• Auditorium Hall A audio routing experienced minor microphone feedback during the opening keynote.\n• Registration capacity was reached 48 hours prior to deadline, resulting in a substantial waitlist.',
                'lessons_learned': 'Reserve secondary overflow auditoriums for high-demand technical summits, and conduct dedicated audio soundchecks with all wireless lapel microphones 60 minutes prior to doors opening.',
                'recommendations': 'Expand future summits into a two-day weekend symposium featuring parallel breakout tracks for beginners and advanced researchers.',
                'is_published': True
            }
        )

        # 9. Bookmarks for student@campus.edu
        EventBookmark.objects.get_or_create(student=users['student@campus.edu'], event=e2)
        EventBookmark.objects.get_or_create(student=users['student@campus.edu'], event=e3)
        EventBookmark.objects.get_or_create(student=users['student@campus.edu'], event=e5)

        # 10. Automatically Issue Certificates for Completed Events
        for completed_evt in [e1, e8, e9]:
            if completed_evt.status == 'COMPLETED':
                CertificateService.issue_certificates_for_event(completed_evt, manager1)

        # 11. Prior Approval Proposals for Coordinator & HOD Demo
        dept_cse = Department.objects.filter(code='CSE').first()
        hod_user = users.get('hod.cse@campus.edu')
        coord_user = users.get('coordinator@campus.edu')

        if dept_cse and hod_user and coord_user:
            prop1, _ = EventProposal.objects.get_or_create(
                title="National Symposium on Sustainable Green Energy & Smart Grids",
                defaults={
                    'coordinator': coord_user,
                    'department': dept_cse,
                    'category': cats['seminar'],
                    'objectives': "Promote interdisciplinary research in clean energy microgrids, renewable storage systems, and AI-driven electrical grid balancing.",
                    'description': "A comprehensive national symposium gathering power systems engineers, green energy startups, and academic faculty to discuss sustainable energy transition.",
                    'intended_audience': "Undergraduate and graduate students from CSE, EEE, and Mechanical Engineering",
                    'expected_attendees': 180,
                    'proposed_date': (now + timedelta(days=25)).date(),
                    'start_time': now + timedelta(days=25, hours=4),
                    'end_time': now + timedelta(days=25, hours=10),
                    'venue': "Main Campus Convention Center (Hall B)",
                    'schedule_agenda': "09:30 AM: Registration & Breakfast\n10:00 AM: Keynote on Hybrid Grids\n02:00 PM: Paper Presentations",
                    'estimated_budget': 35000.00,
                    'budget_breakdown': "Speaker Honorarium: Rs 10,000\nRefreshments: Rs 15,000\nKits: Rs 6,000\nContingency: Rs 4,000",
                    'status': 'SUBMITTED',
                    'assigned_hod': hod_user,
                    'submitted_at': now - timedelta(hours=3),
                }
            )
            ProposalComment.objects.get_or_create(
                proposal=prop1,
                author=coord_user,
                defaults={'message': "Submitting proposal for CSE department approval."}
            )

            EventProposal.objects.get_or_create(
                title="Inter-College Autonomous Drone Racing League & Aerial Obstacle Jam",
                defaults={
                    'coordinator': coord_user,
                    'department': dept_cse,
                    'category': cats['technical'],
                    'objectives': "Competitive testing of student-built FPV racing drones and autonomous computer vision obstacle navigation.",
                    'description': "Indoor and outdoor multi-lap drone racing tournament with electronic timing gates and telemetry tracking.",
                    'intended_audience': "Engineering students with robotics and aeromodelling interest",
                    'expected_attendees': 150,
                    'proposed_date': (now + timedelta(days=35)).date(),
                    'start_time': now + timedelta(days=35, hours=4),
                    'end_time': now + timedelta(days=35, hours=11),
                    'venue': "Campus Indoor Sports Gymnasium",
                    'schedule_agenda': "10:00 AM: Drone Safety Scrutiny\n11:30 AM: Time Trials\n02:00 PM: Finals",
                    'estimated_budget': 42000.00,
                    'status': 'REVISION_REQUESTED',
                    'assigned_hod': hod_user,
                    'revision_notes': "Please submit a signed safety clearance from Campus Security and confirm the installation of full-height containment netting.",
                    'rejection_reason': "Please submit a signed safety clearance from Campus Security and confirm the installation of full-height containment netting.",
                    'submitted_at': now - timedelta(days=2),
                    'reviewed_at': now - timedelta(hours=8),
                }
            )

        self.stdout.write(self.style.SUCCESS("CampusPulse demo data seeding complete!"))
        self.stdout.write(self.style.SUCCESS("Student demo: student@campus.edu / Password123!"))
        self.stdout.write(self.style.SUCCESS("Manager demo: manager@campus.edu / Password123!"))
        self.stdout.write(self.style.SUCCESS("Coordinator demo: coordinator@campus.edu / Password123!"))
        self.stdout.write(self.style.SUCCESS("HOD demo: hod.cse@campus.edu / Password123!"))
        self.stdout.write(self.style.SUCCESS("Admin demo: admin@campus.edu / Password123!"))
