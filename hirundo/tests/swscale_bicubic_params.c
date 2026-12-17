#include <stdio.h>
#include <string.h>
#include <libswscale/swscale.h>
#include <libavutil/mem.h>
int main(int argc, char **argv) {
    double param[2] = { 0.0, 60.0 };
    if (argc > 2) { param[0] = atof(argv[1]); param[1] = atof(argv[2]); }
    int sw = 64, sh = 64, dw = 160, dh = 160;
    struct SwsContext *c = sws_getContext(sw, sh, AV_PIX_FMT_YUV420P, dw, dh, AV_PIX_FMT_RGB4,
                                          SWS_BICUBIC, NULL, NULL, param);
    if (!c) { printf("context refused for B=%g C=%g\n", param[0], param[1]); return 2; }
    uint8_t *src[4] = {0}; int sstride[4] = { sw, sw / 2, sw / 2, 0 };
    for (int i = 0; i < 3; i++) { src[i] = av_malloc(sw * sh); for (int j = 0; j < sw*sh; j++) src[i][j] = (j * 37 + i * 101) & 255; }
    uint8_t *dst[4] = { av_malloc(dw * dh) }; int dstride[4] = { dw };
    sws_scale(c, (const uint8_t * const *)src, sstride, 0, sh, dst, dstride);
    printf("scaled with B=%g C=%g\n", param[0], param[1]);
    sws_freeContext(c);
    return 0;
}
