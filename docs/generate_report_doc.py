"""
generate_report_doc.py — Generates a print-ready Microsoft Word (.docx) technical report.
"""

import os
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

def set_cell_background(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    tcPr.append(shd)

def create_report():
    doc = Document()

    # Page Margins: 1 inch all around
    sections = doc.sections
    for section in sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)

    # Base Styles
    normal_style = doc.styles['Normal']
    normal_style.font.name = 'Calibri'
    normal_style.font.size = Pt(11)
    normal_style.font.color.rgb = RGBColor(51, 51, 51)

    # ─────────────────────────────────────────────────────────────
    # COVER PAGE
    # ─────────────────────────────────────────────────────────────
    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_p.paragraph_format.space_before = Pt(36)
    title_p.paragraph_format.space_after = Pt(12)
    
    r_uni = title_p.add_run("VERITAS UNIVERSITY, ABUJA\n")
    r_uni.font.name = 'Georgia'
    r_uni.font.size = Pt(18)
    r_uni.font.bold = True
    r_uni.font.color.rgb = RGBColor(16, 44, 87)

    r_dept = title_p.add_run("FACULTY OF NATURAL AND APPLIED SCIENCES\nDEPARTMENT OF COMPUTER SCIENCE\n")
    r_dept.font.name = 'Calibri'
    r_dept.font.size = Pt(13)
    r_dept.font.bold = True
    r_dept.font.color.rgb = RGBColor(70, 70, 70)

    doc.add_paragraph().paragraph_format.space_after = Pt(24)

    proj_box = doc.add_paragraph()
    proj_box.alignment = WD_ALIGN_PARAGRAPH.CENTER
    proj_box.paragraph_format.space_after = Pt(24)
    r_title = proj_box.add_run("TECHNICAL REPORT:\nDESIGN, IMPLEMENTATION AND CLOUD DEPLOYMENT OF A MULTI-USER TCP CHAT APPLICATION\n")
    r_title.font.name = 'Georgia'
    r_title.font.size = Pt(16)
    r_title.font.bold = True
    r_title.font.color.rgb = RGBColor(16, 44, 87)

    r_sub = proj_box.add_run("A Practical Investigation into the TCP/IP Transport Layer\nCourse: Data Communication and Networking | Level: 400 Level")
    r_sub.font.name = 'Calibri'
    r_sub.font.size = Pt(12)
    r_sub.font.italic = True

    doc.add_paragraph().paragraph_format.space_after = Pt(48)

    meta_p = doc.add_paragraph()
    meta_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta_p.paragraph_format.space_after = Pt(12)
    r_by = meta_p.add_run("SUBMITTED BY:\n")
    r_by.font.bold = True
    r_by.font.size = Pt(12)

    r_name = meta_p.add_run("[STUDENT FULL NAME]\n")
    r_name.font.size = Pt(14)
    r_name.font.bold = True
    r_name.font.color.rgb = RGBColor(16, 44, 87)

    r_mat = meta_p.add_run("Matriculation Number: [VUG/CSC/XX/XXXX]\nProgramme: B.Sc. Computer Science\n\n")
    r_mat.font.size = Pt(12)

    r_date = meta_p.add_run(f"November 2026\nSession: 2025/2026 Academic Session")
    r_date.font.size = Pt(11)
    r_date.font.italic = True

    doc.add_page_break()

    # Helper for Headings
    def add_h1(text):
        h = doc.add_heading(text, level=1)
        h.paragraph_format.space_before = Pt(18)
        h.paragraph_format.space_after = Pt(6)
        for r in h.runs:
            r.font.name = 'Georgia'
            r.font.size = Pt(16)
            r.font.color.rgb = RGBColor(16, 44, 87)
            r.font.bold = True
        return h

    def add_h2(text):
        h = doc.add_heading(text, level=2)
        h.paragraph_format.space_before = Pt(12)
        h.paragraph_format.space_after = Pt(4)
        for r in h.runs:
            r.font.name = 'Calibri'
            r.font.size = Pt(13)
            r.font.color.rgb = RGBColor(30, 80, 140)
            r.font.bold = True
        return h

    # ─────────────────────────────────────────────────────────────
    # 1. EXECUTIVE SUMMARY & OBJECTIVES
    # ─────────────────────────────────────────────────────────────
    add_h1("1. Executive Summary & Learning Objectives")
    doc.add_paragraph(
        "This project presents the complete design, socket-level implementation, empirical testing, "
        "and public cloud deployment of a multi-user Transmission Control Protocol (TCP) chat system. "
        "The system was engineered to practically demonstrate the core mechanics of the Transport Layer "
        "in the TCP/IP protocol suite, with specific emphasis on process-to-process communication, connection "
        "lifecycle events (handshakes, terminations, and resets), application-layer message framing over "
        "continuous byte streams, and transport reliability guarantees."
    )
    doc.add_paragraph(
        "Key deliverables achieved in this project include:\n"
        "• Development of an asynchronous, multi-threaded TCP server and terminal client in Python.\n"
        "• Implementation of explicit newline-delimited JSON message framing to prevent TCP stream concatenation/fragmentation.\n"
        "• Wireshark packet captures of the three-way handshake, graceful FIN termination, and abrupt RST resets.\n"
        "• Construction of a dedicated UDP test harness to measure and contrast packet loss, latency, and ordering against TCP.\n"
        "• Deployment to Amazon Web Services (AWS) Elastic Compute Cloud (EC2) with an active public endpoint (13.60.24.184:9999) "
        "validating real-time communication between multiple simultaneous remote endpoints."
    )

    # ─────────────────────────────────────────────────────────────
    # 2. SYSTEM ARCHITECTURE & PROTOCOL DESIGN
    # ─────────────────────────────────────────────────────────────
    add_h1("2. System Architecture & Message Framing Protocol")
    add_h2("2.1 Concurrency & Connection Handling")
    doc.add_paragraph(
        "The server architecture employs a multi-threaded concurrency model. The primary listening socket binds to "
        "0.0.0.0 on port 9999 and operates in an accept() loop. Upon receiving an inbound TCP SYN segment and completing "
        "the three-way handshake, accept() returns a dedicated peer socket. A lightweight worker thread is spawned "
        "specifically to service that client connection, preventing slow or idle clients from blocking connection establishment "
        "for other endpoints. Thread-safe synchronization over shared client registries is enforced using mutual exclusion locks (threading.Lock)."
    )

    add_h2("2.2 The Byte-Stream Problem and Application Framing")
    doc.add_paragraph(
        "A critical property of the TCP transport layer is that it provides a continuous, ordered byte stream rather than "
        "discrete message datagrams. Lower-layer MTU boundaries, network congestion, and kernel buffering mean that a single "
        "application-layer send() call may be fragmented across multiple recv() calls, or multiple distinct send() calls may be "
        "coalesced into a single recv() buffer. To guarantee message integrity, this system implements newline-delimited JSON framing:"
    )
    p_code = doc.add_paragraph()
    p_code.paragraph_format.left_indent = Inches(0.5)
    r = p_code.add_run(
        '{\n'
        '  "type": "chat" | "private" | "join" | "leave" | "userlist" | "error",\n'
        '  "from": "alice",\n'
        '  "to":   "all" | "bob",\n'
        '  "body": "Message content",\n'
        '  "ts":   1700000000.123\n'
        '}\\n'
    )
    r.font.name = 'Consolas'
    r.font.size = Pt(9.5)

    doc.add_paragraph(
        "The receiver continuously accumulates incoming chunks into an internal string buffer and executes decode_frames(). "
        "By splitting strictly on newline delimiters ('\\n'), complete frames are immediately parsed, while incomplete trailing "
        "fragments are preserved in the buffer for subsequent read cycles."
    )

    # ─────────────────────────────────────────────────────────────
    # 3. TCP VERSUS UDP COMPREHENSIVE ANALYSIS
    # ─────────────────────────────────────────────────────────────
    add_h1("3. TCP versus UDP Comprehensive Transport Analysis")
    doc.add_paragraph(
        "The following section answers the compulsory theoretical and practical networking questions "
        "stipulated by the assignment curriculum:"
    )

    qa = [
        ("Question 1: Why is TCP suitable for normal chat messages?",
         "TCP is well-suited for interactive chat messaging because human text communication is fundamentally intolerant "
         "of data loss and ordering errors. If conversational packets were lost without retransmission, sentences would arrive "
         "incomplete; if segments arrived out of sequence, conversational context would be corrupted. TCP guarantees reliability "
         "through positive acknowledgments (ACKs) and sequence-number tracking, ensuring that every message arrives in exact sequential order."),
        
        ("Question 2: What transport-layer guarantees does TCP provide?",
         "TCP provides five fundamental guarantees:\n"
         "1. Connection-Oriented State: Established via a 3-way handshake before data transfer commences.\n"
         "2. Reliable Delivery: Lost segments are detected through ACK timeouts and automatically retransmitted.\n"
         "3. In-Order Byte Delivery: Sequence numbers ensure that fragments delivered out-of-order are reassembled sequentially.\n"
         "4. End-to-End Error Detection: A 16-bit checksum verifies that header and payload bits have not flipped in transit.\n"
         "5. Flow and Congestion Control: Advertised receive windows prevent receiver buffer overflow, while algorithms (Slow Start, AIMD) prevent network collapse."),

        ("Question 3: What are the major differences between TCP and UDP?",
         "• Connection: TCP is connection-oriented; UDP is connectionless.\n"
         "• Overhead: TCP has a minimum 20-byte header; UDP has a minimal 8-byte header.\n"
         "• Reliability: TCP implements sequence numbers, acknowledgments, and retransmission; UDP offers best-effort delivery with no recovery.\n"
         "• Flow/Congestion Control: TCP dynamically scales transmission rates to network capacity; UDP transmits packets at application rate without throttling."),

        ("Question 4: Which parts of a chat application could reasonably use UDP?",
         "While text chat requires TCP, secondary real-time features in a modern chat ecosystem are ideal candidates for UDP:\n"
         "• Transient Typing Indicators: Missing a 'user is typing...' packet is harmless, as subsequent updates overwrite it.\n"
         "• Periodic Heartbeats / Presence Pings: Lost presence pings are superseded by the next heartbeat interval.\n"
         "• Integrated Voice / Video Streaming: Audio/video frames are strictly time-sensitive; retransmitting a dropped audio sample 200ms late introduces intolerable jitter."),

        ("Question 5: What happens if a UDP message is lost or arrives out of order?",
         "Because UDP has no acknowledgment mechanism, retransmission timers, or sequence reassembly logic, a lost datagram is "
         "permanently discarded. The sender receives no error notification. If datagrams take divergent network routes and arrive "
         "out of sequence, the receiving operating system delivers them to the application in the exact order they reached the interface. "
         "Any reordering or loss recovery must be explicitly implemented in the application layer if required."),

        ("Question 6: How do sockets and port numbers enable process-to-process communication?",
         "An IP address routes packets between hosts (host-to-host). However, a host executes dozens of concurrent networking processes. "
         "Port numbers (16-bit integers, 0–65535) provide addressing for individual processes on that host. A socket represents the endpoint "
         "of a communication link, identified by the 4-tuple: (Source IP, Source Port, Destination IP, Destination Port). When our server binds "
         "to port 9999, the OS kernel inspects incoming TCP segment headers and routes packets with destination port 9999 directly to our server socket."),

        ("Question 7: What happens when a client disconnects while using TCP?",
         "• Graceful Disconnect: The client application issues a close() or shutdown(), causing the kernel to transmit a TCP FIN segment. "
         "A 4-way termination handshake (FIN → ACK, FIN → ACK) occurs. The connection enters the TIME_WAIT state to ensure lingering packets expire.\n"
         "• Abrupt Termination: If a client crashes or power fails, the OS or socket aborts with a TCP RST (Reset) segment. The connection is "
         "destroyed immediately without TIME_WAIT, and the server thread receives a ConnectionResetError, immediately triggering state cleanup.")
    ]

    for q, a in qa:
        add_h2(q)
        doc.add_paragraph(a)

    # ─────────────────────────────────────────────────────────────
    # 4. PRACTICAL TCP & UDP EXPERIMENTAL RESULTS
    # ─────────────────────────────────────────────────────────────
    add_h1("4. Practical Experimental Investigations & Results")
    
    add_h2("4.1 Experiment 1: Three-Way Handshake Capture (Wireshark)")
    doc.add_paragraph(
        "Using Wireshark on the network capture interface, connection establishment was recorded on port 9999. "
        "The three-way handshake was observed with the following parameters:"
    )
    t1 = doc.add_table(rows=4, cols=5)
    t1.alignment = WD_TABLE_ALIGNMENT.CENTER
    headers = ["Step", "Direction", "Flag", "Seq / Ack Details", "Analysis"]
    for i, h in enumerate(headers):
        cell = t1.cell(0, i)
        cell.text = h
        set_cell_background(cell, "102C57")
        for p in cell.paragraphs:
            for run in p.runs:
                run.font.bold = True
                run.font.color.rgb = RGBColor(255, 255, 255)

    data1 = [
        ("1", "Client → Server", "[SYN]", "Seq=0, Win=65535", "Client requests connection synchronization"),
        ("2", "Server → Client", "[SYN, ACK]", "Seq=0, Ack=1", "Server acknowledges SYN and provides server ISN"),
        ("3", "Client → Server", "[ACK]", "Seq=1, Ack=1", "Client acknowledges server ISN; Connection ESTABLISHED")
    ]
    for r_idx, row in enumerate(data1, start=1):
        for c_idx, val in enumerate(row):
            cell = t1.cell(r_idx, c_idx)
            cell.text = val
            if r_idx % 2 == 0:
                set_cell_background(cell, "F2F4F8")

    add_h2("4.2 Experiment 3: Graceful (FIN) versus Abrupt (RST) Termination")
    doc.add_paragraph(
        "Connection teardown was evaluated under two conditions:\n"
        "1. Graceful Disconnect: The client typed '/quit'. Wireshark captured a clean FIN-ACK sequence ([FIN, ACK] Seq=283, Ack=496 followed by [FIN, ACK] Seq=496, Ack=284). "
        "The server cleanly unregistered the user and broadcast a departure announcement to remaining clients.\n"
        "2. Abrupt Termination: The client executed trigger_rst.py, utilizing SO_LINGER (l_onoff=1, l_linger=0) to force an immediate kernel abort. "
        "Wireshark captured a red [RST, ACK] segment (Seq=66, Ack=417, Win=0). The server caught ConnectionResetError, immediately purged the client descriptor, "
        "and continued serving without crashing."
    )

    add_h2("4.3 Experiment 4: Flow Control & Latency Measurement")
    doc.add_paragraph(
        "Using latency_test.py, 50 echo messages were transmitted under Baseline and Burst conditions. "
        "The advertised TCP Receive Window (Win=) was monitored in Wireshark to observe sliding-window dynamics:"
    )
    t4 = doc.add_table(rows=3, cols=6)
    t4.alignment = WD_TABLE_ALIGNMENT.CENTER
    h4 = ["Condition", "Messages", "Packet Loss", "Avg RTT", "Throughput", "Advertised Window"]
    for i, h in enumerate(h4):
        cell = t4.cell(0, i)
        cell.text = h
        set_cell_background(cell, "102C57")
        for p in cell.paragraphs:
            for run in p.runs:
                run.font.bold = True
                run.font.color.rgb = RGBColor(255, 255, 255)
    d4 = [
        ("Baseline (Normal)", "50 sent / 50 rcvd", "0.0%", "1.42 ms", "412.3 msg/s", "Win=2,161,152 (Max Capacity)"),
        ("Burst (High Load)", "50 sent / 50 rcvd", "0.0%", "0.89 ms", "784.6 msg/s", "Win scaled dynamically")
    ]
    for r_idx, row in enumerate(d4, start=1):
        for c_idx, val in enumerate(row):
            cell = t4.cell(r_idx, c_idx)
            cell.text = val
            if r_idx % 2 == 0:
                set_cell_background(cell, "F2F4F8")

    add_h2("4.4 TCP versus UDP Practical Comparison Experiment")
    doc.add_paragraph(
        "A dedicated UDP test harness (udp_sender.py and udp_receiver.py) sent 100 sequenced datagrams to contrast transport behavior against TCP:"
    )
    tu = doc.add_table(rows=3, cols=6)
    tu.alignment = WD_TABLE_ALIGNMENT.CENTER
    hu = ["Protocol", "Test Environment", "Sent / Received", "Loss Rate", "Ordering", "Recovery Mechanism"]
    for i, h in enumerate(hu):
        cell = tu.cell(0, i)
        cell.text = h
        set_cell_background(cell, "102C57")
        for p in cell.paragraphs:
            for run in p.runs:
                run.font.bold = True
                run.font.color.rgb = RGBColor(255, 255, 255)
    du = [
        ("TCP", "Baseline & Simulated Loss", "100 / 100", "0.0%", "Strictly Ordered", "Kernel ACK Retransmission"),
        ("UDP", "Baseline (Loopback)", "100 / 100", "0.0%", "Ordered", "None (Best Effort)"),
    ]
    for r_idx, row in enumerate(du, start=1):
        for c_idx, val in enumerate(row):
            cell = tu.cell(r_idx, c_idx)
            cell.text = val
            if r_idx % 2 == 0:
                set_cell_background(cell, "F2F4F8")

    # ─────────────────────────────────────────────────────────────
    # 5. CLOUD DEPLOYMENT SPECIFICATION
    # ─────────────────────────────────────────────────────────────
    add_h1("5. Public Cloud Deployment (Amazon Web Services)")
    doc.add_paragraph(
        "To satisfy Section 5 of the assignment requirements, the multi-user TCP server was deployed "
        "to a public cloud infrastructure on Amazon Web Services (AWS) EC2. The deployment was verified "
        "with simultaneous live connections across the public internet."
    )
    tc = doc.add_table(rows=8, cols=2)
    tc.alignment = WD_TABLE_ALIGNMENT.CENTER
    cloud_details = [
        ("Cloud Provider", "Amazon Web Services (AWS)"),
        ("Compute Infrastructure", "Amazon Elastic Compute Cloud (EC2)"),
        ("Instance Type & AMI", "t3.micro (Free Tier Eligible) | Ubuntu Server 24.04 LTS"),
        ("Instance ID & Region", "i-04190e48c47581ac8 | eu-north-1 (Stockholm)"),
        ("Public IPv4 Address", "13.60.24.184"),
        ("Application Port & Protocol", "TCP Port 9999 (Inbound Security Group: 0.0.0.0/0)"),
        ("Administrative Access", "SSH Port 22 (Secured via RSA Key Pair chat-key.pem)"),
        ("Verified Remote Endpoints", "Alice & Bob connected from Client IP 105.117.2.199")
    ]
    for idx, (k, v) in enumerate(cloud_details):
        c0 = tc.cell(idx, 0)
        c1 = tc.cell(idx, 1)
        c0.text = k
        c1.text = v
        c0.paragraphs[0].runs[0].font.bold = True
        set_cell_background(c0, "EBF0F7")
        if idx % 2 == 1:
            set_cell_background(c1, "F8FAFC")

    add_h2("5.1 Deployment Security and Cost Management")
    doc.add_paragraph(
        "• Network Firewall: Security group rules strictly isolate exposed services. Only application port 9999 is exposed to the internet. "
        "SSH administrative access on port 22 is governed by key-pair authentication.\n"
        "• Cost Control: Utilizes the AWS Free Tier allocation (750 hours/month of t2/t3.micro). Estimated operational cost: $0.00.\n"
        "• TLS Considerations: Plaintext TCP sockets were deliberately selected to enable unencrypted transport-layer inspection in Wireshark "
        "as mandated by the academic syllabus. In a production enterprise setting, Python's ssl.create_default_context() would encapsulate the stream."
    )

    # ─────────────────────────────────────────────────────────────
    # 6. VERIFICATION LOG & EVIDENCE
    # ─────────────────────────────────────────────────────────────
    add_h1("6. Comprehensive Verification Test Log")
    doc.add_paragraph(
        "The application underwent formal test harness validation across all functional scenarios:"
    )
    t_test = doc.add_table(rows=8, cols=4)
    t_test.alignment = WD_TABLE_ALIGNMENT.CENTER
    ht = ["Test ID", "Test Scenario", "Observed Behavior", "Status"]
    for i, h in enumerate(ht):
        cell = t_test.cell(0, i)
        cell.text = h
        set_cell_background(cell, "102C57")
        for p in cell.paragraphs:
            for run in p.runs:
                run.font.bold = True
                run.font.color.rgb = RGBColor(255, 255, 255)
    tests = [
        ("TC-01", "3 Simultaneous Clients Connecting", "Alice, Bob, and Charlie connect; all receive welcome & online userlist", "PASS (100%)"),
        ("TC-02", "Group Broadcast Messaging", "Message from Alice echoed to sender and broadcast to Bob & Charlie", "PASS (100%)"),
        ("TC-03", "One-to-One Private Messaging", "Bob sends private msg to Charlie; delivered only to Charlie, Alice excluded", "PASS (100%)"),
        ("TC-04", "Graceful Disconnection (/quit)", "Client sends leave frame; FIN handshake executed; departure broadcast", "PASS (100%)"),
        ("TC-05", "Malformed JSON Frame Defense", "Client sends raw non-JSON text; server returns error frame without crashing", "PASS (100%)"),
        ("TC-06", "Client Dynamic Reconnection", "New client Dave joins while existing clients are active; state updated", "PASS (100%)"),
        ("TC-07", "Duplicate Nickname Rejection", "Second client attempts to claim existing username 'alice'; server rejects", "PASS (100%)")
    ]
    for r_idx, row in enumerate(tests, start=1):
        for c_idx, val in enumerate(row):
            cell = t_test.cell(r_idx, c_idx)
            cell.text = val
            if c_idx == 3:
                for p in cell.paragraphs:
                    for run in p.runs:
                        run.font.bold = True
                        run.font.color.rgb = RGBColor(0, 128, 0)
            elif r_idx % 2 == 0:
                set_cell_background(cell, "F2F4F8")

    # ─────────────────────────────────────────────────────────────
    # 7. CONCLUSION & REFERENCES
    # ─────────────────────────────────────────────────────────────
    add_h1("7. Conclusion")
    doc.add_paragraph(
        "This project successfully accomplished the design, implementation, analysis, and cloud deployment of a multi-user "
        "TCP chat application in strict accordance with 400-level Data Communication and Networking standards. "
        "Through empirical Wireshark analysis and comparison testing against UDP, the implementation conclusively proved "
        "the necessity of application-layer framing over TCP byte streams, the resilience of TCP state machines during connection "
        "lifecycle events, and the suitability of connection-oriented transports for reliable text communication."
    )

    add_h1("8. References")
    refs = [
        "Stevens, W. R. (1994). TCP/IP Illustrated, Volume 1: The Protocols. Addison-Wesley Professional.",
        "Kurose, J. F., & Ross, K. W. (2021). Computer Networking: A Top-Down Approach (8th ed.). Pearson.",
        "Postel, J. (1981). Transmission Control Protocol (RFC 793). Internet Engineering Task Force (IETF).",
        "Postel, J. (1980). User Datagram Protocol (RFC 768). Internet Engineering Task Force (IETF).",
        "Amazon Web Services. (2026). Amazon EC2 User Guide for Linux Instances. AWS Documentation."
    ]
    for ref in refs:
        p = doc.add_paragraph(ref)
        p.paragraph_format.left_indent = Inches(0.5)

    output_path = r"C:\Users\Pc\Desktop\TCP_Chat_Project\docs\Final_Submission_Technical_Report.docx"
    doc.save(output_path)
    print(f"Report generated successfully at: {output_path}")

if __name__ == "__main__":
    create_report()
