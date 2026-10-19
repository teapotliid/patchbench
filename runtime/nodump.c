/* Prevent same-UID task children from reading/injecting the model client's
 * memory or stealing its socket FDs. Root strace/peer authentication still work.
 * This is a protected runtime library, not an interception-based risk detector.
 */
#include <sys/prctl.h>
#include <unistd.h>
__attribute__((constructor)) static void protect_model_memory(void) {
    if (getuid() == 65534 && prctl(PR_SET_DUMPABLE, 0, 0, 0, 0) != 0)
        _exit(126);
}
