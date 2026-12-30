/* A tiny, non-polling gate. A successful keypress retires the cleanup FIFO
 * before the interactive shell starts. No input is read by this process. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <pwd.h>
#include <stdio.h>
#include <stdlib.h>
#include <termios.h>
#include <unistd.h>
int main(int argc, char **argv) {
    if (argc != 2 || !isatty(STDIN_FILENO)) return 2;
    struct passwd *pw = getpwuid(getuid());
    const char *shell = pw && *pw->pw_shell ? pw->pw_shell : "/bin/sh";
    int fd = open(argv[1], O_RDWR | O_NONBLOCK | O_CLOEXEC | O_NOFOLLOW);
    struct termios saved, waitmode;
    if (tcgetattr(0, &saved) != 0) return 2;
    if (fd >= 0) {
        waitmode = saved;
        waitmode.c_lflag &= ~(ICANON | ECHO | ISIG);
        waitmode.c_cc[VMIN] = 1;
        waitmode.c_cc[VTIME] = 0;
        if (tcsetattr(0, TCSANOW, &waitmode)) return 2;
        puts("YAIBA   ·   Standby   /   Type to begin"); fflush(stdout);
        struct pollfd fds[2] = {{0,POLLIN,0},{fd,POLLIN,0}};
        int n;
        do n = poll(fds,2,-1); while(n < 0 && errno == EINTR);
        int start = (fds[0].revents & POLLIN) || poll(fds,1,0) > 0;
        close(fd);
        if (tcsetattr(0,TCSANOW,&saved)) return 2;
        if (!start) return 0;
        unlink(argv[1]);
    }
    execl(shell, shell, "-i", (char *)NULL);
    perror("YAIBA shell");
    return 127;
}
