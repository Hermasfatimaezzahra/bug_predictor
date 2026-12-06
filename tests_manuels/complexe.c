/* complexe.c : une fonction longue avec beaucoup de branches */
#include <stdio.h>
#include <string.h>

int traiter_commande(const char *cmd, int *etat, int nb, char tampon[256]) {
    int i, j, total = 0, erreurs = 0;
    if (cmd == NULL || etat == NULL) return -1;
    for (i = 0; i < nb; i++) {
        if (etat[i] < 0) {
            erreurs++;
            if (erreurs > 3) { printf("trop d'erreurs\n"); return -2; }
            continue;
        }
        switch (cmd[i % strlen(cmd)]) {
        case 'a': total += etat[i]; break;
        case 's': total -= etat[i]; break;
        case 'm': total *= (etat[i] ? etat[i] : 1); break;
        case 'd':
            if (etat[i] == 0) { erreurs++; break; }
            total /= etat[i];
            break;
        case 'c':
            for (j = 0; j < etat[i] && j < 255; j++) {
                tampon[j] = (char)('a' + (j % 26));
                if (tampon[j] == 'z') tampon[j] = 'Z';
            }
            tampon[j] = '\0';
            break;
        case 'r':
            while (total > 1000) { total -= 1000; if (total % 7 == 0) break; }
            break;
        default:
            if (etat[i] > 100 && total < 0) total = 0;
            else if (etat[i] > 50) total += 1;
            else if (etat[i] > 10) total += 2;
            else total += 3;
        }
        if (total > 100000 || total < -100000) {
            printf("débordement probable à l'indice %d\n", i);
            total = 0;
        }
    }
    for (i = 0; i < nb; i++) {
        if (etat[i] == total) printf("égalité en %d\n", i);
        else if (etat[i] > total) etat[i] -= 1;
        else etat[i] += 1;
    }
    if (erreurs) printf("%d erreurs\n", erreurs);
    return total;
}

int lire_nombre(const char *s) {
    int n = 0, signe = 1;
    if (*s == '-') { signe = -1; s++; }
    while (*s >= '0' && *s <= '9') { n = n * 10 + (*s - '0'); s++; }
    return n * signe;
}
