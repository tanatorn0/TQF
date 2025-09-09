import 'package:flutter/material.dart';
import 'package:flutter_screenutil/flutter_screenutil.dart';
import 'package:google_sign_in/google_sign_in.dart' as gsi;

class Login extends StatefulWidget {
  const Login({super.key});
  @override
  State<Login> createState() => _LoginState();
}

class _LoginState extends State<Login> {
  final gsi.GoogleSignIn _googleSignIn = gsi.GoogleSignIn(scopes: <String>['email', 'profile']);
  bool _loading = false;
  String? _error;

  Future<void> _signInWithGoogle() async {
    setState(() { _loading = true; _error = null; });
    try {
      final account = await _googleSignIn.signInSilently() ?? await _googleSignIn.signIn();
      if (account == null) { setState(() => _loading = false); return; }
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('ยินดีต้อนรับ ${account.displayName ?? account.email}')),
      );
      setState(() => _loading = false);
      // TODO: Navigator.pushReplacement(...) ไปหน้า Home
    } catch (e) {
      setState(() { _loading = false; _error = 'ไม่สามารถเข้าสู่ระบบได้: $e'; });
    }
  }

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;

    return Scaffold(
      backgroundColor: Colors.white, // พื้นหลังสีขาว
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: EdgeInsets.symmetric(horizontal: 24.w),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Image.asset('assets/images/Logologo.png', height: 120.h, fit: BoxFit.contain),
                24.verticalSpace,

                Column(
                  children: [
                    // บรรทัดแรก: บังคับให้เป็นบรรทัดเดียวและย่ออัตโนมัติ
                    SizedBox(
                      width: 0.9.sw, // กว้าง 90% ของจอ (ใช้ ScreenUtil)
                      child: FittedBox(
                        fit: BoxFit.scaleDown, // ย่อขนาดถ้าข้อความยาวเกิน
                        child: Text(
                          'ระบบกรอบมาตรฐานคุณวุฒิระดับอุดมศึกษาแห่งชาติ',
                          maxLines: 1,
                          textAlign: TextAlign.center,
                          style: Theme.of(context).textTheme.titleMedium?.copyWith(
                                fontWeight: FontWeight.w700,
                              ),
                        ),
                      ),
                    ),
                    4.verticalSpace,
                    // บรรทัดสอง: (มคอ.) แยกบรรทัดตามต้องการ
                    Text(
                      '(มคอ.)',
                      textAlign: TextAlign.center,
                      style: Theme.of(context).textTheme.titleMedium?.copyWith(
                            fontWeight: FontWeight.w700,
                          ),
                    ),
                  ],
                ),

                28.verticalSpace,

                SizedBox(
                  width: 280.w,
                  height: 48.h,
                  child: OutlinedButton(
                    onPressed: _loading ? null : _signInWithGoogle,
                    style: OutlinedButton.styleFrom(
                      shape: const StadiumBorder(),
                      side: BorderSide(color: Theme.of(context).colorScheme.outline),
                      backgroundColor: const Color(0xFFFEF7FF),
                      padding: EdgeInsets.symmetric(horizontal: 16.w),
                    ),
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Padding(
                          padding: EdgeInsets.only(right: 8.w),
                          child: Image.asset(
                            'assets/images/Google.png',
                            width: 22.w,
                            height: 22.w,
                          ),
                        ),
                        Text(
                          'เข้าสู่ระบบด้วย Google',
                          style: TextStyle(
                            fontSize: 16.sp,
                            fontWeight: FontWeight.w600,
                            color: Colors.black,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),


                if (_loading) ...[
                  16.verticalSpace,
                  SizedBox(width: 24.w, height: 24.w, child: const CircularProgressIndicator(strokeWidth: 2)),
                ],
                if (_error != null) ...[
                  12.verticalSpace,
                  Text(_error!, style: TextStyle(color: cs.error, fontSize: 13.sp), textAlign: TextAlign.center),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}
