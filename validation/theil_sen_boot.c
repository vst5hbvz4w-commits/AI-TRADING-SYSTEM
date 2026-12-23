/* theil_sen_boot.c — Theil-Sen slope + residual moving-block bootstrap.
 *
 * Part of the Phase 2 validation (plan section 2, step 3).  Used for the
 * EUR/USD Stooq-vs-ECB ratio trend; the same procedure is specified for
 * the (unavailable) LBMA gold comparison.
 *
 * Usage:
 *   theil_sen_boot <input_file> <output_file> <block> <reps> <seed>
 *
 * Input file: one value per line — the series y_t (t = 1..n).
 * Output file: line 1: "<beta> <alpha>" (Theil-Sen slope and intercept
 *   of the original series, alpha = median(y_t - beta*t));
 *   then <reps> lines, one bootstrap Theil-Sen slope per line.
 *
 * Procedure (exactly as in the plan):
 *   beta  = median of all pairwise slopes (y_j - y_i) / (j - i), i < j
 *   alpha = median(y_t - beta*t)
 *   eps_t = y_t - (alpha + beta*t); eps^c_t = eps_t - mean(eps)
 *   per replicate: resample eps^c in moving blocks of <block> consecutive
 *   days (start uniform in [0, n-block], with replacement, concatenated
 *   to length >= n, truncated to n); y*_t = alpha + beta*t + eps^c*_t;
 *   recompute the Theil-Sen slope of (t, y*_t).
 *
 * Theil-Sen slope via binary search on the inversion count: for a
 * candidate slope s, the number of pairwise slopes < s equals the number
 * of inversions of a_t = y_t - s*t (pairs i<j with a_i > a_j), counted
 * exactly with a bottom-up mergesort.  The median is the average of the
 * two middle order statistics (even number of pairs).
 *
 * RNG: splitmix64, seeded with <seed> (deterministic).
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>

static uint64_t rng_state;

static uint64_t rng_next(void) {
    uint64_t z = (rng_state += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

/* Uniform integer in [0, n). */
static long rng_below(long n) {
    return (long)(rng_next() % (uint64_t)n);
}

static int cmp_double(const void *a, const void *b) {
    double x = *(const double *)a, y = *(const double *)b;
    return (x > y) - (x < y);
}

static double median_of(double *v, long n) {
    double *tmp = malloc(n * sizeof(double));
    if (!tmp) { fprintf(stderr, "oom\n"); exit(1); }
    memcpy(tmp, v, n * sizeof(double));
    qsort(tmp, n, sizeof(double), cmp_double);
    double m;
    if (n % 2 == 1) m = tmp[n / 2];
    else m = 0.5 * (tmp[n / 2 - 1] + tmp[n / 2]);
    free(tmp);
    return m;
}

/* Bottom-up mergesort that sorts a[0..n) and returns the number of
 * inversions (pairs i<j with a[i] > a[j]).  Uses buf as scratch. */
static long long merge_count(double *a, double *buf, long n) {
    long long inv = 0;
    for (long width = 1; width < n; width *= 2) {
        for (long lo = 0; lo < n; lo += 2 * width) {
            long mid = lo + width < n ? lo + width : n;
            long hi = lo + 2 * width < n ? lo + 2 * width : n;
            long i = lo, j = mid, k = lo;
            while (i < mid && j < hi) {
                if (a[i] <= a[j]) buf[k++] = a[i++];
                else {
                    buf[k++] = a[j++];
                    inv += (mid - i);
                }
            }
            while (i < mid) buf[k++] = a[i++];
            while (j < hi) buf[k++] = a[j++];
            for (long t = lo; t < hi; t++) a[t] = buf[t];
        }
    }
    return inv;
}

/* Number of pairwise slopes (y_j - y_i)/(j-i), i<j, that are < s.
 * Equals the inversion count of a_t = y_t - s*t (t = 1..n). */
static long long count_less(const double *y, long n, double s,
                            double *work, double *buf) {
    for (long t = 0; t < n; t++)
        work[t] = y[t] - s * (double)(t + 1);
    return merge_count(work, buf, n);
}

/* k-th smallest pairwise slope (1-based k, 1 <= k <= n*(n-1)/2). */
static double kth_slope(const double *y, long n, long long k,
                        double *work, double *buf) {
    double lo = -0.05, hi = 0.05;
    if (count_less(y, n, lo, work, buf) >= k) {
        fprintf(stderr, "kth_slope: slope below bracket\n");
        exit(1);
    }
    if (count_less(y, n, hi, work, buf) < k) {
        fprintf(stderr, "kth_slope: slope outside bracket\n");
        exit(1);
    }
    for (int it = 0; it < 40; it++) {
        double mid = 0.5 * (lo + hi);
        if (count_less(y, n, mid, work, buf) < k) lo = mid;
        else hi = mid;
    }
    return 0.5 * (lo + hi);
}

static double theil_sen_slope(const double *y, long n,
                              double *work, double *buf) {
    long long m = n * (n - 1) / 2;
    if (m % 2 == 1) return kth_slope(y, n, (m + 1) / 2, work, buf);
    double a = kth_slope(y, n, m / 2, work, buf);
    double b = kth_slope(y, n, m / 2 + 1, work, buf);
    return 0.5 * (a + b);
}

int main(int argc, char **argv) {
    if (argc != 6) {
        fprintf(stderr,
            "usage: %s <input> <output> <block> <reps> <seed>\n", argv[0]);
        return 2;
    }
    const char *in_path = argv[1], *out_path = argv[2];
    long block = atol(argv[3]);
    long reps = atol(argv[4]);
    rng_state = (uint64_t)strtoull(argv[5], NULL, 10);

    FILE *f = fopen(in_path, "r");
    if (!f) { perror("input"); return 1; }
    long cap = 1 << 16, n = 0;
    double *y = malloc(cap * sizeof(double));
    if (!y) { fprintf(stderr, "oom\n"); return 1; }
    double v;
    while (fscanf(f, "%lf", &v) == 1) {
        if (n == cap) {
            cap *= 2;
            y = realloc(y, cap * sizeof(double));
            if (!y) { fprintf(stderr, "oom\n"); return 1; }
        }
        y[n++] = v;
    }
    fclose(f);
    if (n < 3 || block < 1 || block > n || reps < 1) {
        fprintf(stderr, "bad input: n=%ld block=%ld reps=%ld\n", n, block, reps);
        return 1;
    }

    double *work = malloc(n * sizeof(double));
    double *buf = malloc(n * sizeof(double));
    double *resid = malloc(n * sizeof(double));
    double *boot = malloc(n * sizeof(double));
    if (!work || !buf || !resid || !boot) { fprintf(stderr, "oom\n"); return 1; }

    double beta = theil_sen_slope(y, n, work, buf);
    double *detr = malloc(n * sizeof(double));
    if (!detr) { fprintf(stderr, "oom\n"); return 1; }
    for (long t = 0; t < n; t++) detr[t] = y[t] - beta * (double)(t + 1);
    double alpha = median_of(detr, n);
    free(detr);

    double mean_eps = 0.0;
    for (long t = 0; t < n; t++) {
        resid[t] = y[t] - (alpha + beta * (double)(t + 1));
        mean_eps += resid[t];
    }
    mean_eps /= (double)n;
    for (long t = 0; t < n; t++) resid[t] -= mean_eps;  /* centred */

    FILE *out = fopen(out_path, "w");
    if (!out) { perror("output"); return 1; }
    fprintf(out, "%.17g %.17g\n", beta, alpha);

    long nstarts = n - block + 1;
    for (long r = 0; r < reps; r++) {
        long filled = 0;
        while (filled < n) {
            long start = rng_below(nstarts);
            long take = block;
            if (filled + take > n) take = n - filled;
            for (long k = 0; k < take; k++)
                boot[filled + k] = resid[start + k];
            filled += take;
        }
        double *ys = malloc(n * sizeof(double));
        if (!ys) { fprintf(stderr, "oom\n"); return 1; }
        for (long t = 0; t < n; t++)
            ys[t] = alpha + beta * (double)(t + 1) + boot[t];
        double bs = theil_sen_slope(ys, n, work, buf);
        free(ys);
        fprintf(out, "%.17g\n", bs);
    }
    fclose(out);
    return 0;
}
