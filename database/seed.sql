-- =====================================================================
-- CampusPulse - Seed Data for Local Demonstration
-- Default password for all seed accounts: Password123!
-- =====================================================================

USE `campuspulse`;

SET FOREIGN_KEY_CHECKS = 0;

-- 1. Categories
INSERT INTO `categories` (`id`, `slug`, `name`, `icon`, `description`, `color`, `display_order`) VALUES
(1, 'technical', 'Technical & Coding', 'code', 'Coding competitions, hack nights, and tech symposiums', '#4f46e5', 1),
(2, 'hackathon', 'Hackathons', 'terminal', 'Multi-day sprint hackathons, prototype builds, and design jams', '#7c3aed', 2),
(3, 'cultural', 'Cultural & Arts', 'music', 'Musical concerts, dance festivals, theater, and arts showcases', '#db2777', 3),
(4, 'workshop', 'Hands-on Workshops', 'tool', 'Interactive skill-building labs, maker sessions, and masterclasses', '#0284c7', 4),
(5, 'seminar', 'Seminars & Talks', 'book-open', 'Guest speaker lectures, research colloquiums, and panel discussions', '#059669', 5),
(6, 'sports', 'Sports & Fitness', 'activity', 'Inter-department leagues, esports tournaments, and athletic meets', '#ea580c', 6)
ON DUPLICATE KEY UPDATE `name`=VALUES(`name`);

-- 2. Users (Password is Password123! for all)
-- Hash: $2y$10$F.VPgM.aV4Q.LQlH9F7SWuMULWsNtoi21x4D9d4oYmXQvr6GCJ4su
INSERT INTO `users` (`id`, `email`, `password_hash`, `role`, `full_name`, `student_id`, `department`, `year_of_study`, `interests`, `created_at`) VALUES
-- Event Managers
(1, 'manager@campus.edu', '$2y$10$F.VPgM.aV4Q.LQlH9F7SWuMULWsNtoi21x4D9d4oYmXQvr6GCJ4su', 'EVENT_MANAGER', 'Dr. Sarah Jenkins', NULL, 'Computer Science & Engineering', NULL, '["technical","hackathon","seminar"]', '2026-09-01 09:00:00'),
(2, 'manager2@campus.edu', '$2y$10$F.VPgM.aV4Q.LQlH9F7SWuMULWsNtoi21x4D9d4oYmXQvr6GCJ4su', 'EVENT_MANAGER', 'Marcus Vance', NULL, 'Student Activities Board', NULL, '["cultural","sports","workshop"]', '2026-09-01 09:30:00'),

-- Students
(3, 'student@campus.edu', '$2y$10$F.VPgM.aV4Q.LQlH9F7SWuMULWsNtoi21x4D9d4oYmXQvr6GCJ4su', 'STUDENT', 'Alex Rivera', 'CS-2023-042', 'Computer Science', 3, '["technical","hackathon","workshop"]', '2026-09-05 10:00:00'),
(4, 'maya@campus.edu', '$2y$10$F.VPgM.aV4Q.LQlH9F7SWuMULWsNtoi21x4D9d4oYmXQvr6GCJ4su', 'STUDENT', 'Maya Chen', 'ME-2024-019', 'Mechanical Engineering', 2, '["cultural","workshop","sports"]', '2026-09-06 11:15:00'),
(5, 'liam@campus.edu', '$2y$10$F.VPgM.aV4Q.LQlH9F7SWuMULWsNtoi21x4D9d4oYmXQvr6GCJ4su', 'STUDENT', 'Liam Patel', 'EE-2023-088', 'Electrical Engineering', 3, '["technical","seminar"]', '2026-09-07 14:20:00'),
(6, 'zoe@campus.edu', '$2y$10$F.VPgM.aV4Q.LQlH9F7SWuMULWsNtoi21x4D9d4oYmXQvr6GCJ4su', 'STUDENT', 'Zoe Washington', 'DS-2025-102', 'Data Science', 1, '["hackathon","technical","workshop"]', '2026-09-08 09:45:00'),
(7, 'ethan@campus.edu', '$2y$10$F.VPgM.aV4Q.LQlH9F7SWuMULWsNtoi21x4D9d4oYmXQvr6GCJ4su', 'STUDENT', 'Ethan Brooks', 'CS-2024-055', 'Computer Science', 2, '["technical","hackathon"]', '2026-09-09 13:10:00'),
(8, 'ananya@campus.edu', '$2y$10$F.VPgM.aV4Q.LQlH9F7SWuMULWsNtoi21x4D9d4oYmXQvr6GCJ4su', 'STUDENT', 'Ananya Sharma', 'BA-2023-012', 'Business Administration', 3, '["cultural","seminar"]', '2026-09-10 16:30:00'),
(9, 'noah@campus.edu', '$2y$10$F.VPgM.aV4Q.LQlH9F7SWuMULWsNtoi21x4D9d4oYmXQvr6GCJ4su', 'STUDENT', 'Noah Kim', 'CS-2025-077', 'Computer Science', 1, '["technical","sports"]', '2026-09-11 10:00:00'),
(10, 'chloe@campus.edu', '$2y$10$F.VPgM.aV4Q.LQlH9F7SWuMULWsNtoi21x4D9d4oYmXQvr6GCJ4su', 'STUDENT', 'Chloe Dubois', 'Bio-2024-034', 'Biotechnology', 2, '["workshop","seminar"]', '2026-09-12 11:20:00'),
(11, 'daniel@campus.edu', '$2y$10$F.VPgM.aV4Q.LQlH9F7SWuMULWsNtoi21x4D9d4oYmXQvr6GCJ4su', 'STUDENT', 'Daniel Garcia', 'CS-2023-091', 'Computer Science', 3, '["technical","hackathon"]', '2026-09-13 15:40:00'),
(12, 'priya@campus.edu', '$2y$10$F.VPgM.aV4Q.LQlH9F7SWuMULWsNtoi21x4D9d4oYmXQvr6GCJ4su', 'STUDENT', 'Priya Raman', 'EE-2024-061', 'Electrical Engineering', 2, '["workshop","cultural"]', '2026-09-14 09:15:00')
ON DUPLICATE KEY UPDATE `full_name`=VALUES(`full_name`);

-- 3. Events
INSERT INTO `events` (`id`, `manager_id`, `category_id`, `title`, `slug`, `summary`, `description`, `cover_image`, `venue`, `map_link`, `start_time`, `end_time`, `registration_deadline`, `capacity`, `eligibility`, `required_materials`, `status`, `tags`, `created_at`) VALUES
-- Event 1: Completed event with attendance history (for testing Excel export, reviews, and retrospective)
(1, 1, 1, 'Campus Tech Summit 2026: Generative AI & Cloud Architecture', 'campus-tech-summit-2026', 
'A high-impact symposium featuring senior engineers from leading cloud architectures discussing LLM deployment, multi-agent frameworks, and vector search scalability.',
'The Annual Campus Tech Summit brings together student innovators, researchers, and distinguished industry practitioners. This year we delve into end-to-end Generative AI infrastructure, modern vector databases, distributed training, and cost-efficient cloud inference pipelines. Attendees will participate in interactive architecture tear-downs, lightning keynotes, and a networking mixer with research lab leads.',
'covers/tech-summit.jpg', 'Grand University Auditorium (Hall A)', 'https://maps.google.com/?q=Campus+Grand+Auditorium',
DATE_SUB(NOW(), INTERVAL 5 DAY), DATE_SUB(NOW(), INTERVAL 5 DAY) + INTERVAL 4 HOUR, DATE_SUB(NOW(), INTERVAL 6 DAY),
60, 'Open to all Engineering & Science students', 'Laptop recommended for architecture teardowns, student ID badge for entry',
'COMPLETED', 'ai,cloud,architecture,engineering,networking', DATE_SUB(NOW(), INTERVAL 20 DAY)),

-- Event 2: Upcoming flagship hackathon (happening in next 4 days)
(2, 1, 2, 'HackPulse 2026: 36-Hour National Collegiate Hackathon', 'hackpulse-2026-national-hackathon',
'Join 150+ student developers, designers, and domain thinkers building rapid prototypes in healthtech, sustainability, and autonomous agents for $10,000 in prizes.',
'HackPulse 2026 is our flagship weekend hackathon! Form teams of up to 4 members or join our pre-event matchmaking session. You will receive 36 hours of dedicated lab access, high-speed fiber internet, gourmet catering, hardware loan kits (Arduino, Raspberry Pi, ESP32), and mentorship from veteran tech leads. Final submissions will be evaluated live by our panel of venture judges and faculty leads.',
'covers/hackpulse.jpg', 'Student Innovation Center & Maker Labs', 'https://maps.google.com/?q=Innovation+Center',
DATE_ADD(NOW(), INTERVAL 4 DAY), DATE_ADD(NOW(), INTERVAL 6 DAY), DATE_ADD(NOW(), INTERVAL 3 DAY),
150, 'Enrolled undergraduate and graduate students with valid university ID', 'Personal laptop, charger, sleeping gear if staying overnight, hardware accessories',
'PUBLISHED', 'hackathon,coding,innovation,prototyping,ai,prizes', DATE_SUB(NOW(), INTERVAL 14 DAY)),

-- Event 3: Upcoming workshop (happening in next 8 days)
(3, 1, 4, 'Hands-on Workshop: Building Autonomous Micro-Robots', 'hands-on-micro-robots-workshop',
'Learn embedded C++, sensor fusion, and PID control algorithms while assembling your own autonomous obstacle-avoiding rover in this 3-hour maker workshop.',
'Designed for beginners and intermediate robotics enthusiasts, this hands-on workshop covers micro-controller architecture, ultrasonic sensor integration, motor driver PWM control, and feedback loops. All physical components are provided during the session. By the end of the lab, your rover will navigate an unknown maze autonomously.',
'covers/robotics.jpg', 'Engineering Building 3, Mechatronics Lab 104', 'https://maps.google.com/?q=Mechatronics+Lab',
DATE_ADD(NOW(), INTERVAL 8 DAY), DATE_ADD(NOW(), INTERVAL 8 DAY) + INTERVAL 3 HOUR, DATE_ADD(NOW(), INTERVAL 7 DAY),
40, 'Open to all departments; 1st & 2nd year students strongly encouraged', 'Standard USB-A or USB-C compatible laptop with VS Code or Arduino IDE installed',
'PUBLISHED', 'robotics,iot,embedded,hardware,workshop', DATE_SUB(NOW(), INTERVAL 10 DAY)),

-- Event 4: Upcoming cultural showcase (happening in next 12 days)
(4, 2, 3, 'Spring Symphony & Indie Band Showcase 2026', 'spring-symphony-indie-showcase-2026',
'An electrifying evening of university orchestral compositions, classical fusion, and headline performances from the campus indie band collective.',
'Celebrate the arts under the stars! The annual Spring Symphony features 45 student musicians performing classical reinterpretations, followed by an energetic 90-minute indie rock and jazz set. Food trucks, student art pop-up galleries, and acoustic lounge seating will be open throughout the amphitheater.',
'covers/cultural.jpg', 'Open Air Campus Amphitheater', 'https://maps.google.com/?q=Campus+Amphitheater',
DATE_ADD(NOW(), INTERVAL 12 DAY), DATE_ADD(NOW(), INTERVAL 12 DAY) + INTERVAL 4 HOUR, DATE_ADD(NOW(), INTERVAL 11 DAY),
300, 'Open to all students, staff, and alumni', 'Student ID card for entrance gate verification',
'PUBLISHED', 'music,cultural,arts,concert,bands,festival', DATE_SUB(NOW(), INTERVAL 7 DAY)),

-- Event 5: Seminar (happening in next 18 days)
(5, 1, 5, 'Quantum Computing & Post-Quantum Cryptography Seminar', 'quantum-computing-cryptography-seminar',
'Explore qubit coherence, Shor''s algorithm impact on RSA, and lattice-based post-quantum key encapsulation with visiting research scientist Dr. Elena Vance.',
'As quantum hardware approaches practical supremacy, traditional public-key encryption faces imminent obsolescence. In this colloquium, Dr. Vance walks through lattice-based cryptographic primitives, NIST post-quantum standardization candidates, and quantum circuit simulation frameworks in Python.',
'covers/quantum.jpg', 'Science Block Lecture Hall C', 'https://maps.google.com/?q=Lecture+Hall+C',
DATE_ADD(NOW(), INTERVAL 18 DAY), DATE_ADD(NOW(), INTERVAL 18 DAY) + INTERVAL 2 HOUR, DATE_ADD(NOW(), INTERVAL 17 DAY),
80, 'Open to 2nd, 3rd, and 4th year students, and graduate researchers', 'Notepad or tablet for note-taking',
'PUBLISHED', 'quantum,cryptography,security,seminar,research', DATE_SUB(NOW(), INTERVAL 5 DAY)),

-- Event 6: Sports Tournament (happening in next 22 days)
(6, 2, 6, 'Inter-Department Badminton & Table Tennis Tournament 2026', 'inter-department-badminton-tournament-2026',
'Compete for departmental glory across singles, doubles, and mixed-doubles brackets in our weekend campus racket sports championship.',
'The annual Inter-Department tournament features round-robin qualifying stages followed by single-elimination medal brackets. Trophies and departmental points awarded for 1st, 2nd, and 3rd place finishes. Certified campus referees will officiate all matches. Refreshments and hydration stations provided.',
'covers/badminton.jpg', 'Campus Sports Complex, Indoor Courts 1-4', 'https://maps.google.com/?q=Campus+Sports+Complex',
DATE_ADD(NOW(), INTERVAL 22 DAY), DATE_ADD(NOW(), INTERVAL 23 DAY), DATE_ADD(NOW(), INTERVAL 20 DAY),
100, 'All currently enrolled students in good academic standing', 'Non-marking indoor court shoes and athletic gear; rackets can be checked out if needed',
'PUBLISHED', 'sports,fitness,badminton,tournament,athletics', DATE_SUB(NOW(), INTERVAL 3 DAY)),

-- Event 7: Draft event (manager 1 working draft)
(7, 1, 1, 'Cybersecurity Capture The Flag (CTF) Spring Qualifier', 'cybersecurity-ctf-spring-qualifier',
'Solve real-world web exploitation, binary reverse engineering, forensics, and cryptography challenges in this 6-hour sprint CTF.',
'Test your penetration testing and defensive skills across realistic challenge categories. Top 5 solo hackers and top 3 teams will advance directly to the Statewide Collegiate Cyber League finals. Challenge environments deployed dynamically on cloud containers.',
'covers/ctf.jpg', 'Cyber Labs 201 & Virtual Range', 'https://maps.google.com/?q=Cyber+Labs',
DATE_ADD(NOW(), INTERVAL 30 DAY), DATE_ADD(NOW(), INTERVAL 30 DAY) + INTERVAL 6 HOUR, DATE_ADD(NOW(), INTERVAL 28 DAY),
75, 'Open to all students with basic Linux / networking familiarity', 'Laptop with Kali Linux or containerized penetration testing tools',
'DRAFT', 'security,ctf,cybersecurity,linux,hacking', DATE_SUB(NOW(), INTERVAL 1 DAY))
ON DUPLICATE KEY UPDATE `title`=VALUES(`title`);

-- 4. Event FAQs
INSERT INTO `event_faqs` (`event_id`, `question`, `answer`, `display_order`) VALUES
(1, 'Are slides and code repositories shared after the summit?', 'Yes, all keynote slide decks and sample architecture code will be emailed to verified attendees within 24 hours of session completion.', 1),
(1, 'Is lunch provided during the 4-hour summit?', 'Yes, light refreshments, barista coffee, and afternoon artisan sandwiches will be served at the Hall A mezzanine.', 2),
(1, 'Can first-year students attend?', 'Absolutely! While the topics touch upon distributed systems, foundational primers will be provided for all curious students.', 3),
(2, 'Do I need a pre-formed team to register for HackPulse?', 'No! You can register individually and join our team matchmaking channel on Discord or attend the in-person team building session Friday at 5:00 PM.', 1),
(2, 'Can we work on pre-existing projects?', 'No. To ensure fairness, all code, designs, and prototype assets must be authored during the 36-hour hackathon period.', 2),
(2, 'Is hardware available for loan?', 'Yes, the Maker Lab will loan ESP32 boards, sensors, soldering stations, and 3D printing filaments upon valid student ID deposit.', 3),
(3, 'Do I need prior robotics or soldering experience?', 'None at all. The workshop is designed step-by-step with plug-and-play jumper cables and breadboards so beginners can succeed.', 1),
(3, 'Do I get to take the micro-robot home?', 'Teams can purchase their rover hardware kit at subsidized student cost ($15), or leave it with the club for future workshops.', 2)
ON DUPLICATE KEY UPDATE `answer`=VALUES(`answer`);

-- 5. Event RSVPs (Registrations)
-- For Completed Event 1 (12 registered students)
INSERT INTO `event_rsvps` (`event_id`, `student_id`, `status`, `registered_at`) VALUES
(1, 3, 'REGISTERED', DATE_SUB(NOW(), INTERVAL 15 DAY)),
(1, 4, 'REGISTERED', DATE_SUB(NOW(), INTERVAL 14 DAY)),
(1, 5, 'REGISTERED', DATE_SUB(NOW(), INTERVAL 14 DAY)),
(1, 6, 'REGISTERED', DATE_SUB(NOW(), INTERVAL 13 DAY)),
(1, 7, 'REGISTERED', DATE_SUB(NOW(), INTERVAL 12 DAY)),
(1, 8, 'REGISTERED', DATE_SUB(NOW(), INTERVAL 11 DAY)),
(1, 9, 'REGISTERED', DATE_SUB(NOW(), INTERVAL 10 DAY)),
(1, 10, 'REGISTERED', DATE_SUB(NOW(), INTERVAL 9 DAY)),
(1, 11, 'REGISTERED', DATE_SUB(NOW(), INTERVAL 8 DAY)),
(1, 12, 'REGISTERED', DATE_SUB(NOW(), INTERVAL 7 DAY))
ON DUPLICATE KEY UPDATE `status`=VALUES(`status`);

-- For Upcoming Event 2 (HackPulse)
INSERT INTO `event_rsvps` (`event_id`, `student_id`, `status`, `registered_at`) VALUES
(2, 3, 'REGISTERED', DATE_SUB(NOW(), INTERVAL 5 DAY)),
(2, 6, 'REGISTERED', DATE_SUB(NOW(), INTERVAL 4 DAY)),
(2, 7, 'REGISTERED', DATE_SUB(NOW(), INTERVAL 3 DAY)),
(2, 9, 'REGISTERED', DATE_SUB(NOW(), INTERVAL 2 DAY)),
(2, 11, 'REGISTERED', DATE_SUB(NOW(), INTERVAL 1 DAY))
ON DUPLICATE KEY UPDATE `status`=VALUES(`status`);

-- For Upcoming Event 3 (Robotics Workshop)
INSERT INTO `event_rsvps` (`event_id`, `student_id`, `status`, `registered_at`) VALUES
(3, 4, 'REGISTERED', DATE_SUB(NOW(), INTERVAL 4 DAY)),
(3, 5, 'REGISTERED', DATE_SUB(NOW(), INTERVAL 3 DAY)),
(3, 10, 'REGISTERED', DATE_SUB(NOW(), INTERVAL 2 DAY)),
(3, 12, 'REGISTERED', DATE_SUB(NOW(), INTERVAL 1 DAY))
ON DUPLICATE KEY UPDATE `status`=VALUES(`status`);

-- 6. Event Bookmarks
INSERT INTO `event_bookmarks` (`student_id`, `event_id`, `created_at`) VALUES
(3, 2, DATE_SUB(NOW(), INTERVAL 5 DAY)),
(3, 5, DATE_SUB(NOW(), INTERVAL 2 DAY)),
(4, 4, DATE_SUB(NOW(), INTERVAL 3 DAY)),
(6, 2, DATE_SUB(NOW(), INTERVAL 4 DAY))
ON DUPLICATE KEY UPDATE `created_at`=VALUES(`created_at`);

-- 7. Attendance Sessions
-- Event 1: Completed attendance session
INSERT INTO `attendance_sessions` (`id`, `event_id`, `manager_id`, `status`, `session_secret`, `started_at`, `stopped_at`, `created_at`) VALUES
(1, 1, 1, 'STOPPED', '9a2f4c1e8b7d6053f2a1e4c8b9d7e6f5a3b2c1d0e9f8a7b6c5d4e3f2a1b0c9d8', DATE_SUB(NOW(), INTERVAL 5 DAY) + INTERVAL 15 MINUTE, DATE_SUB(NOW(), INTERVAL 5 DAY) + INTERVAL 3 HOUR, DATE_SUB(NOW(), INTERVAL 5 DAY) + INTERVAL 15 MINUTE),
-- Event 2: Active attendance session demo for testing live QR / manual checkin
(2, 2, 1, 'ACTIVE', '3b1c8f9e2d7a6045b8a9c0d1e2f3a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e0f1', NOW(), NULL, NOW())
ON DUPLICATE KEY UPDATE `status`=VALUES(`status`);

-- 8. Attendance Records (10 of the 12 registered students attended Event 1; students 11 and 12 were absent)
INSERT INTO `attendance_records` (`event_id`, `session_id`, `student_id`, `method`, `verified_at`, `ip_address`) VALUES
(1, 1, 3, 'QR_SCAN', DATE_SUB(NOW(), INTERVAL 5 DAY) + INTERVAL 20 MINUTE, '127.0.0.1'),
(1, 1, 4, 'QR_SCAN', DATE_SUB(NOW(), INTERVAL 5 DAY) + INTERVAL 22 MINUTE, '127.0.0.1'),
(1, 1, 5, 'MANUAL_CODE', DATE_SUB(NOW(), INTERVAL 5 DAY) + INTERVAL 25 MINUTE, '127.0.0.1'),
(1, 1, 6, 'QR_SCAN', DATE_SUB(NOW(), INTERVAL 5 DAY) + INTERVAL 27 MINUTE, '127.0.0.1'),
(1, 1, 7, 'QR_SCAN', DATE_SUB(NOW(), INTERVAL 5 DAY) + INTERVAL 30 MINUTE, '127.0.0.1'),
(1, 1, 8, 'MANUAL_CODE', DATE_SUB(NOW(), INTERVAL 5 DAY) + INTERVAL 33 MINUTE, '127.0.0.1'),
(1, 1, 9, 'QR_SCAN', DATE_SUB(NOW(), INTERVAL 5 DAY) + INTERVAL 35 MINUTE, '127.0.0.1'),
(1, 1, 10, 'QR_SCAN', DATE_SUB(NOW(), INTERVAL 5 DAY) + INTERVAL 40 MINUTE, '127.0.0.1')
ON DUPLICATE KEY UPDATE `method`=VALUES(`method`);

-- 9. Event Photos (for Event 1)
INSERT INTO `event_photos` (`id`, `event_id`, `manager_id`, `file_path`, `original_name`, `caption`, `latitude`, `longitude`, `location_name`, `has_exif_gps`, `is_published`, `created_at`) VALUES
(1, 1, 1, 'photos/summit-keynote.jpg', 'keynote-opening.jpg', 'Keynote address on scalable LLM deployment in Hall A', 37.77492900, -122.41941600, 'Grand University Auditorium', 1, 1, DATE_SUB(NOW(), INTERVAL 5 DAY) + INTERVAL 1 HOUR),
(2, 1, 1, 'photos/summit-networking.jpg', 'networking-session.jpg', 'Students engaging with cloud architecture mentors during the afternoon coffee break', 37.77510000, -122.41920000, 'Mezzanine Lounge', 1, 1, DATE_SUB(NOW(), INTERVAL 5 DAY) + INTERVAL 3 HOUR),
(3, 1, 1, 'photos/summit-panel.jpg', 'industry-panel.jpg', 'Panel discussion on the ethical implications of agentic autonomous frameworks', 37.77492900, -122.41941600, 'Main Stage', 1, 1, DATE_SUB(NOW(), INTERVAL 5 DAY) + INTERVAL 2 HOUR)
ON DUPLICATE KEY UPDATE `caption`=VALUES(`caption`);

-- 10. Post-Event Retrospective Report (for Event 1)
INSERT INTO `event_retrospectives` (`event_id`, `manager_id`, `overview`, `outcomes`, `what_went_well`, `challenges`, `lessons_learned`, `recommendations`, `is_published`, `created_at`) VALUES
(1, 1, 
'The Campus Tech Summit 2026 successfully convened 10 participating student innovators and 4 industry leaders for an intensive exploration of LLM deployment, vector search databases, and cloud engineering principles.',
'Key outcomes included 3 open-source architecture templates published to the student GitHub org, 4 students securing summer research interviews, and unanimous positive feedback on the practical live teardowns.',
'1. Attendance rate reached 80% with rapid check-ins via rotating QR codes.
2. The speaker panel engaged deeply with technical student queries.
3. Audio/visual streaming setup operated flawlessly without latency.',
'1. The afternoon networking mezzanine reached peak capacity causing minor congestion.
2. Q&A session ran 15 minutes over scheduled time, compressing the final networking block.',
'1. Providing pre-reading materials significantly elevated the technical depth of student audience questions.
2. QR check-in rotation reduced entrance queues from 12 minutes to under 2 minutes.',
'1. Reserve a secondary overflow lounge for future tech summits.
2. Allocate strict 5-minute time limits for audience questions to preserve the master schedule.',
1, DATE_SUB(NOW(), INTERVAL 4 DAY))
ON DUPLICATE KEY UPDATE `overview`=VALUES(`overview`);

-- 11. Organizer Credits (for Event 1 and Event 2)
INSERT INTO `organizer_credits` (`event_id`, `name`, `role`, `contribution`, `public_link`, `display_order`) VALUES
(1, 'Dr. Sarah Jenkins', 'Faculty Advisor & Chair', 'Curated academic program and secured industry keynote speakers', 'https://campus.edu/faculty/sjenkins', 1),
(1, 'Alex Rivera', 'Student Technical Lead', 'Coordinated live architecture teardowns and cloud sandbox infrastructure', 'https://github.com/alexrivera-demo', 2),
(1, 'Maya Chen', 'Logistics Coordinator', 'Managed venue reservations, attendee check-in stations, and catering', NULL, 3),
(2, 'Marcus Vance', 'Lead Organizer', 'Overseeing sponsor relations, venue logistics, and hackathon schedules', NULL, 1),
(2, 'Dr. Sarah Jenkins', 'Judging Panel Lead', 'Coordinating faculty evaluation criteria and rubric scoring', 'https://campus.edu/faculty/sjenkins', 2)
ON DUPLICATE KEY UPDATE `role`=VALUES(`role`);

-- 12. Student Reviews & Manager Responses (for Event 1)
INSERT INTO `reviews` (`event_id`, `student_id`, `rating`, `feedback`, `manager_response`, `responded_at`, `created_at`) VALUES
(1, 3, 5, 'Phenomenal summit! The live architecture tear-down of vector database scaling was one of the most practical demonstrations I have seen on campus. The QR check-in was seamless too.', 'Thank you Alex! We are thrilled that the distributed vector search segment resonated with you. Hope to see you at HackPulse next week!', DATE_SUB(NOW(), INTERVAL 3 DAY), DATE_SUB(NOW(), INTERVAL 4 DAY)),
(1, 4, 4, 'Very insightful presentations and great industry connections. The only minor gripe was that the mezzanine lounge was crowded during coffee break, but overall well worth attending.', 'Great feedback Maya! We noted the lounge capacity bottleneck in our official retrospective and will be booking an auxiliary terrace next semester.', DATE_SUB(NOW(), INTERVAL 3 DAY), DATE_SUB(NOW(), INTERVAL 4 DAY))
ON DUPLICATE KEY UPDATE `feedback`=VALUES(`feedback`);

SET FOREIGN_KEY_CHECKS = 1;
