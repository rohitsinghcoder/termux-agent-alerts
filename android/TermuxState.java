import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.List;

/**
 * Lightweight Android foreground/screen visibility checker for com.termux.
 * Uses reflective Android service calls. The process list is scoped to our UID.
 */
public class TermuxState {
    private static Object getService(String name) throws Exception {
        Class<?> sm = Class.forName("android.os.ServiceManager");
        Method m = sm.getMethod("getService", String.class);
        return m.invoke(null, name);
    }

    private static Object asInterface(String stubClassName, Object binder) throws Exception {
        Class<?> stub = Class.forName(stubClassName);
        Class<?> iBinder = Class.forName("android.os.IBinder");
        Method m = stub.getMethod("asInterface", iBinder);
        return m.invoke(null, binder);
    }

    public static void main(String[] args) {
        Boolean interactive = null;
        Boolean locked = null;
        int termuxImportance = -1;
        int termuxReason = -1;
        int termuxProcessState = -1;
        int termuxPid = -1;
        StringBuilder procs = new StringBuilder("[");

        // 1. Screen interactive (ON vs OFF)
        try {
            Object pmBinder = getService("power");
            if (pmBinder != null) {
                Object pm = asInterface("android.os.IPowerManager$Stub", pmBinder);
                Object res = pm.getClass().getMethod("isInteractive").invoke(pm);
                if (res instanceof Boolean) {
                    interactive = (Boolean) res;
                }
            }
        } catch (Throwable ignored) {
        }

        // 2. Keyguard locked (Lockscreen vs Unlocked)
        try {
            Object wmBinder = getService("window");
            if (wmBinder != null) {
                Object wm = asInterface("android.view.IWindowManager$Stub", wmBinder);
                Object res = wm.getClass().getMethod("isKeyguardLocked").invoke(wm);
                if (res instanceof Boolean) {
                    locked = (Boolean) res;
                }
            }
        } catch (Throwable ignored) {
        }

        // 3. Own app process importance (IMPORTANCE_FOREGROUND == 100 when TermuxActivity is visible)
        try {
            Object am = null;
            try {
                Class<?> amClass = Class.forName("android.app.ActivityManager");
                am = amClass.getMethod("getService").invoke(null);
            } catch (Throwable ignored) {
                Class<?> amn = Class.forName("android.app.ActivityManagerNative");
                am = amn.getMethod("getDefault").invoke(null);
            }

            if (am != null) {
                @SuppressWarnings("unchecked")
                List<Object> list = (List<Object>) am.getClass().getMethod("getRunningAppProcesses").invoke(am);
                if (list != null) {
                    boolean first = true;
                    for (Object info : list) {
                        Class<?> cls = info.getClass();
                        String name = String.valueOf(cls.getField("processName").get(info));
                        int imp = cls.getField("importance").getInt(info);
                        int reason = cls.getField("importanceReasonCode").getInt(info);
                        int pid = cls.getField("pid").getInt(info);
                        int pstate = -1;
                        try {
                            Field f = cls.getDeclaredField("processState");
                            f.setAccessible(true);
                            pstate = f.getInt(info);
                        } catch (Throwable ignored) {
                        }

                        if (!first) procs.append(",");
                        first = false;
                        procs.append("{\"name\":\"").append(name.replace("\"", ""))
                             .append("\",\"pid\":").append(pid)
                             .append(",\"importance\":").append(imp)
                             .append(",\"reason\":").append(reason)
                             .append(",\"pstate\":").append(pstate)
                             .append("}");

                        if ("com.termux".equals(name)) {
                            termuxImportance = imp;
                            termuxReason = reason;
                            termuxProcessState = pstate;
                            termuxPid = pid;
                        }
                    }
                }
            }
        } catch (Throwable ignored) {
        }
        procs.append("]");

        // Viewing Termux iff: screen is ON, phone is unlocked (if known), and com.termux is IMPORTANCE_FOREGROUND (100)
        // Note: IMPORTANCE_FOREGROUND (100) with processState == 2 (TOP) or reason == 0 means visible top activity.
        boolean screenOn = (interactive == null) ? true : interactive;
        boolean unlocked = (locked == null) ? true : !locked;
        boolean topApp = (termuxImportance == 100);
        if (termuxProcessState >= 0) {
            // Android ActivityManager.PROCESS_STATE_TOP == 2
            topApp = (termuxProcessState == 2);
        }
        boolean viewing = screenOn && unlocked && topApp;

        System.out.println(
            "{\"interactive\":" + (interactive == null ? "null" : interactive)
            + ",\"locked\":" + (locked == null ? "null" : locked)
            + ",\"termux_pid\":" + termuxPid
            + ",\"termux_importance\":" + termuxImportance
            + ",\"termux_reason\":" + termuxReason
            + ",\"termux_pstate\":" + termuxProcessState
            + ",\"viewing\":" + viewing
            + ",\"procs\":" + procs
            + "}"
        );
    }
}
