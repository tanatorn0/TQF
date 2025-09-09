import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;

class HomeTeacher extends StatefulWidget {
  const HomeTeacher({
    super.key,
    required this.email,                 // <-- รับอีเมลจากหน้า Login
    this.fallbackDisplayName = '',       // <-- ชื่อสำรองขณะยังโหลด
    this.onLogout,
    this.onOpenMK3,
    this.onOpenMK4,
    this.onOpenMK5,
    this.onOpenMK6,
  });

  final String email;
  final String fallbackDisplayName;

  final VoidCallback? onLogout;
  final VoidCallback? onOpenMK3;
  final VoidCallback? onOpenMK4;
  final VoidCallback? onOpenMK5;
  final VoidCallback? onOpenMK6;

  @override
  State<HomeTeacher> createState() => _HomeTeacherState();
}

class _HomeTeacherState extends State<HomeTeacher> {
  bool _loading = true;
  String? _error;

  String _userName = '';
  String _role = 'อาจารย์';

  String get _baseUrl {
    // Android emulator ต้องเรียก 10.0.2.2 เพื่อเข้าถึง localhost ของเครื่อง
    return Platform.isAndroid ? 'http://10.0.2.2:5000' : 'http://127.0.0.1:5000';
    // ถ้า deploy จริง เปลี่ยนเป็นโดเมน/ไอพีเซิร์ฟเวอร์ของคุณ
  }

  @override
  void initState() {
    super.initState();
    _fetchUser();
  }

  Future<void> _fetchUser() async {
    setState(() {
      _loading = true;
      _error = null;
    });

    try {
      final uri = Uri.parse('$_baseUrl/api/users/by-email')
          .replace(queryParameters: {'email': widget.email});
      final res = await http.get(uri, headers: {'Accept': 'application/json'});

      if (res.statusCode != 200) {
        throw Exception('HTTP ${res.statusCode}: ${res.body}');
      }

      final data = json.decode(res.body) as Map<String, dynamic>;
      if (data['found'] == true && data['user'] is Map) {
        final user = data['user'] as Map<String, dynamic>;
        final first = (user['firstname'] ?? '').toString().trim();
        final last  = (user['surname'] ?? '').toString().trim();
        final name  = (first.isEmpty && last.isEmpty) ? widget.fallbackDisplayName : '$first $last'.trim();
        final role  = (user['position'] ?? 'อาจารย์').toString().trim();

        setState(() {
          _userName = name.isEmpty ? widget.fallbackDisplayName : name;
          _role = role.isEmpty ? 'อาจารย์' : role;
          _loading = false;
        });
      } else {
        // ไม่พบใน DB → ใช้ข้อมูลสำรองจาก Google
        setState(() {
          _userName = widget.fallbackDisplayName.isEmpty ? widget.email : widget.fallbackDisplayName;
          _role = 'อาจารย์';
          _loading = false;
        });
      }
    } catch (e) {
      setState(() {
        _error = 'โหลดข้อมูลผู้ใช้ไม่สำเร็จ: $e';
        _userName = widget.fallbackDisplayName.isEmpty ? widget.email : widget.fallbackDisplayName;
        _loading = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;

    // Loading / Error states
    if (_loading) {
      return Scaffold(
        backgroundColor: Colors.white,
        body: SafeArea(
          child: Center(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: const [
                CircularProgressIndicator(),
                SizedBox(height: 12),
                Text('กำลังโหลดข้อมูลผู้ใช้...')
              ],
            ),
          ),
        ),
      );
    }

    if (_error != null) {
      return Scaffold(
        backgroundColor: Colors.white,
        body: SafeArea(
          child: Center(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(_error!, textAlign: TextAlign.center, style: const TextStyle(color: Colors.red)),
                  const SizedBox(height: 12),
                  ElevatedButton(
                    onPressed: _fetchUser,
                    child: const Text('ลองใหม่'),
                  ),
                ],
              ),
            ),
          ),
        ),
      );
    }

    // ===== หน้าปกติ =====
    return Scaffold(
      backgroundColor: Colors.white,
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: _fetchUser,
          child: Column(
            children: [
              // ===== Header =====
              Container(
                width: double.infinity,
                color: const Color(0xFF05B4B4),
                padding: const EdgeInsets.fromLTRB(16, 12, 16, 16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Image.asset(
                          'assets/images/Logologo.png',
                          height: 28,
                          fit: BoxFit.contain,
                          errorBuilder: (_, __, ___) => const SizedBox(height: 28),
                          semanticLabel: 'โลโก้ BUSIT',
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    Row(
                      crossAxisAlignment: CrossAxisAlignment.center,
                      children: [
                        CircleAvatar(
                          radius: 26,
                          backgroundColor: Colors.white,
                          child: Icon(Icons.person, size: 32, color: cs.primary),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                _userName,
                                style: const TextStyle(
                                  color: Colors.white,
                                  fontSize: 16,
                                  fontWeight: FontWeight.w800,
                                ),
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                              ),
                              Text(
                                _role,
                                style: TextStyle(
                                  color: Colors.white.withOpacity(0.9),
                                  fontSize: 12,
                                  fontWeight: FontWeight.w500,
                                ),
                              ),
                            ],
                          ),
                        ),
                        _LogoutChip(onTap: widget.onLogout),
                      ],
                    ),
                    const SizedBox(height: 12),
                    Text(
                      'ระบบกรอบมาตรฐานคุณวุฒิระดับอุดมศึกษาแห่งชาติ (มคอ.)',
                      style: TextStyle(
                        color: Colors.white.withOpacity(0.95),
                        fontSize: 12.5,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ],
                ),
              ),

              // ===== เนื้อหา =====
              Expanded(
                child: SingleChildScrollView(
                  physics: const AlwaysScrollableScrollPhysics(),
                  padding: const EdgeInsets.fromLTRB(16, 20, 16, 24),
                  child: Column(
                    children: [
                      _MenuPill(text: 'ตรวจสอบสถานะการส่ง มคอ. 3', onTap: widget.onOpenMK3),
                      const SizedBox(height: 14),
                      _MenuPill(text: 'ตรวจสอบสถานะการส่ง มคอ. 4', onTap: widget.onOpenMK4),
                      const SizedBox(height: 14),
                      _MenuPill(text: 'ตรวจสอบสถานะการส่ง มคอ. 5', onTap: widget.onOpenMK5),
                      const SizedBox(height: 14),
                      _MenuPill(text: 'ตรวจสอบสถานะการส่ง มคอ. 6', onTap: widget.onOpenMK6),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _MenuPill extends StatelessWidget {
  const _MenuPill({required this.text, this.onTap});

  final String text;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;

    return Material(
      color: const Color(0xFFFEF7FF),
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: cs.outline.withOpacity(0.6)),
      ),
      child: InkWell(
        borderRadius: BorderRadius.circular(16),
        onTap: onTap == null ? null : onTap,
        child: Container(
          width: double.infinity,
          padding: const EdgeInsets.symmetric(vertical: 16, horizontal: 18),
          alignment: Alignment.center,
          child: Text(
            text,
            textAlign: TextAlign.center,
            style: const TextStyle(
              fontSize: 14.5,
              fontWeight: FontWeight.w700,
              color: Colors.black87,
            ),
          ),
        ),
      ),
    );
  }
}

class _LogoutChip extends StatelessWidget {
  const _LogoutChip({this.onTap});
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: const Color(0xFFE8F0FF),
      shape: const StadiumBorder(),
      child: InkWell(
        onTap: onTap == null ? null : onTap,
        customBorder: const StadiumBorder(),
        child: const Padding(
          padding: EdgeInsets.symmetric(horizontal: 12, vertical: 8),
          child: Text(
            'ออกจากระบบ',
            style: TextStyle(
              color: Color(0xFF0B57D0),
              fontSize: 12.5,
              fontWeight: FontWeight.w800,
            ),
          ),
        ),
      ),
    );
  }
}
