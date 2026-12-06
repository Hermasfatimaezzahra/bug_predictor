/* gros.c : une très longue fonction (plus de 200 lignes) */
#include <stdio.h>
#include <string.h>

int interpreter(const char *cmd, int *etat, int nb) {
    int i, total = 0, erreurs = 0;
    if (cmd == NULL || etat == NULL) return -1;
    for (i = 0; i < nb; i++) {
        if (etat[i] < 0) { erreurs++; continue; }
        switch (cmd[i % strlen(cmd)]) {
        case 'a':
            if (etat[i] > 0) {
                total += etat[i] * 1;
                if (total % 2 == 0) erreurs++;
            } else {
                total -= 1;
            }
            break;
        case 'b':
            if (etat[i] > 3) {
                total += etat[i] * 2;
                if (total % 3 == 0) erreurs++;
            } else {
                total -= 2;
            }
            break;
        case 'c':
            if (etat[i] > 6) {
                total += etat[i] * 3;
                if (total % 4 == 0) erreurs++;
            } else {
                total -= 3;
            }
            break;
        case 'd':
            if (etat[i] > 9) {
                total += etat[i] * 4;
                if (total % 5 == 0) erreurs++;
            } else {
                total -= 4;
            }
            break;
        case 'e':
            if (etat[i] > 12) {
                total += etat[i] * 5;
                if (total % 6 == 0) erreurs++;
            } else {
                total -= 5;
            }
            break;
        case 'f':
            if (etat[i] > 15) {
                total += etat[i] * 6;
                if (total % 7 == 0) erreurs++;
            } else {
                total -= 6;
            }
            break;
        case 'g':
            if (etat[i] > 18) {
                total += etat[i] * 7;
                if (total % 8 == 0) erreurs++;
            } else {
                total -= 7;
            }
            break;
        case 'h':
            if (etat[i] > 21) {
                total += etat[i] * 8;
                if (total % 9 == 0) erreurs++;
            } else {
                total -= 8;
            }
            break;
        case 'i':
            if (etat[i] > 24) {
                total += etat[i] * 9;
                if (total % 10 == 0) erreurs++;
            } else {
                total -= 9;
            }
            break;
        case 'j':
            if (etat[i] > 27) {
                total += etat[i] * 10;
                if (total % 11 == 0) erreurs++;
            } else {
                total -= 10;
            }
            break;
        case 'k':
            if (etat[i] > 30) {
                total += etat[i] * 11;
                if (total % 12 == 0) erreurs++;
            } else {
                total -= 11;
            }
            break;
        case 'l':
            if (etat[i] > 33) {
                total += etat[i] * 12;
                if (total % 13 == 0) erreurs++;
            } else {
                total -= 12;
            }
            break;
        case 'm':
            if (etat[i] > 36) {
                total += etat[i] * 13;
                if (total % 14 == 0) erreurs++;
            } else {
                total -= 13;
            }
            break;
        case 'n':
            if (etat[i] > 39) {
                total += etat[i] * 14;
                if (total % 15 == 0) erreurs++;
            } else {
                total -= 14;
            }
            break;
        case 'o':
            if (etat[i] > 42) {
                total += etat[i] * 15;
                if (total % 16 == 0) erreurs++;
            } else {
                total -= 15;
            }
            break;
        case 'p':
            if (etat[i] > 45) {
                total += etat[i] * 16;
                if (total % 17 == 0) erreurs++;
            } else {
                total -= 16;
            }
            break;
        case 'q':
            if (etat[i] > 48) {
                total += etat[i] * 17;
                if (total % 18 == 0) erreurs++;
            } else {
                total -= 17;
            }
            break;
        case 'r':
            if (etat[i] > 51) {
                total += etat[i] * 18;
                if (total % 19 == 0) erreurs++;
            } else {
                total -= 18;
            }
            break;
        case 's':
            if (etat[i] > 54) {
                total += etat[i] * 19;
                if (total % 20 == 0) erreurs++;
            } else {
                total -= 19;
            }
            break;
        case 't':
            if (etat[i] > 57) {
                total += etat[i] * 20;
                if (total % 21 == 0) erreurs++;
            } else {
                total -= 20;
            }
            break;
        case 'u':
            if (etat[i] > 60) {
                total += etat[i] * 21;
                if (total % 22 == 0) erreurs++;
            } else {
                total -= 21;
            }
            break;
        case 'v':
            if (etat[i] > 63) {
                total += etat[i] * 22;
                if (total % 23 == 0) erreurs++;
            } else {
                total -= 22;
            }
            break;
        case 'w':
            if (etat[i] > 66) {
                total += etat[i] * 23;
                if (total % 24 == 0) erreurs++;
            } else {
                total -= 23;
            }
            break;
        case 'x':
            if (etat[i] > 69) {
                total += etat[i] * 24;
                if (total % 25 == 0) erreurs++;
            } else {
                total -= 24;
            }
            break;
        case 'y':
            if (etat[i] > 72) {
                total += etat[i] * 25;
                if (total % 26 == 0) erreurs++;
            } else {
                total -= 25;
            }
            break;
        default:
            total += 1;
        }
        if (total > 100000 || total < -100000) {
            printf("débordement probable à l'indice %d\n", i);
            total = 0;
        }
    }
    if (erreurs) printf("%d erreurs\n", erreurs);
    return total;
}

int carre(int x) { return x * x; }
