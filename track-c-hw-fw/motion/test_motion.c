#include "motion.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

static void check_foot(links_mm l, vec3 p) {
    joints_rad q;
    assert(leg_ik(l,p,&q));
    double r = l.coxa + l.femur*cos(q.elevation) + l.tibia*cos(q.elevation-q.knee);
    double z = l.femur*sin(q.elevation) + l.tibia*sin(q.elevation-q.knee);
    assert(fabs(r*cos(q.yaw)-p.x) < 1e-8);
    assert(fabs(r*sin(q.yaw)-p.y) < 1e-8);
    assert(fabs(z-p.z) < 1e-8);
}

static void check_gaits(links_mm l, double radius) {
    vec3 neutral = {l.coxa+l.femur, 0, -l.tibia};
    double quarter=acos(0);
    vec3 hip = {3,4,0}, origin = {1,2,3};
    // Known 90 degree transforms isolate each inverse rotation.
    vec3 local=local_target((vec3){4,2,9},origin,quarter,0,hip,quarter);
    assert(fabs(local.x-2)<1e-8 && fabs(local.y)<1e-8 && fabs(local.z)<1e-8);
    local=local_target((vec3){1,6,-2},origin,0,quarter,hip,0);
    assert(fabs(local.x-2)<1e-8 && fabs(local.y)<1e-8 && fabs(local.z)<1e-8);
    joints_rad q;
    assert(!sole_ik(l,neutral,l.tibia,&q));
    assert(!sole_ik(l,neutral,NAN,&q));
    assert(!sole_ik(l,neutral,0,&q));
    assert(leg_ik(l,neutral,&q));
    assert(fabs(q.elevation)<1e-8 && fabs(q.knee-acos(0))<1e-8 && q.yaw==0);
    printf("Neutral %.2f %.2f %.2f mm\n",neutral.x,neutral.y,neutral.z);
    assert(!leg_ik(l,(vec3){l.coxa,0,-1},&q));
    assert(!leg_ik(l,(vec3){l.coxa+l.femur+l.tibia,0,0},&q));
    assert(!leg_ik(l,(vec3){NAN,0,0},&q));
    assert(!step_offset(TRIPOD,LF,1,1,1,1,&neutral));
    for (int g=TRIPOD; g<=WAVE; ++g) {
        for (int i=0; i<600; ++i) {
            int swinging=0;
            for (int leg=0; leg<LEGS; ++leg) {
                vec3 d;
                assert(step_offset(g,leg,(i+0.5)/600,8,6,5,&d));
                assert(fabs(d.x)<=4 && fabs(d.y)<=3 && d.z>=0 && d.z<=5);
                swinging += d.z>0;
                vec3 p = {neutral.x+d.x,d.y,neutral.z+d.z};
                check_foot(l,p);
                assert(sole_ik(l,p,radius,&q));
                double r = l.coxa + l.femur*cos(q.elevation)
                         + (l.tibia-radius)*cos(q.elevation-q.knee);
                double z = l.femur*sin(q.elevation)
                         + (l.tibia-radius)*sin(q.elevation-q.knee)-radius;
                assert(fabs(r*cos(q.yaw)-p.x)<1e-8);
                assert(fabs(r*sin(q.yaw)-p.y)<1e-8);
                assert(fabs(z-p.z)<1e-8);
            }
            assert(swinging==(g==TRIPOD?3:1));
        }
    }
    puts("7200 gait samples, IK/FK error below 1e-8 mm per axis");
}

static void check_pulses(void) {
    joints_rad legs[LEGS];
    double logical[CHANNELS];
    for (int i=0; i<LEGS; ++i) legs[i]=(joints_rad){2*i,2*i+1,16+i};
    map_angles(legs,(double[]){12,13,14,15},logical);
    for (int i=0; i<CHANNELS; ++i) assert(logical[i]==i);
    // Synthetic test data only. No default calibration in the library.
    calibration c = {0};
    uint16_t frame[CHANNELS] = {0};
    double a[CHANNELS] = {0};
    assert(!pulse_frame(&c,a,frame));
    for (int i=0; i<CHANNELS; ++i) {
        c.min_us[i]=1100; c.max_us[i]=1900; c.center_us[i]=1500;
        c.signed_us_per_rad[i] = i%2 ? -500 : 500;
        c.trim_us[i]=i-10;
        c.zero_rad[i]=0.5;
        a[i]=0.7;
    }
    assert(pulse_frame(&c,a,frame));
    for (int i=0; i<CHANNELS; ++i) assert(frame[i]==1490+i+(i%2?-100:100));
    a[0]=0.4; a[21]=3;
    assert(!pulse_frame(&c,a,frame) && frame[0]==1590);
    a[21]=NAN;
    assert(!pulse_frame(&c,a,frame));
    puts("22 channels, reversal, trim and atomic rejection OK");
}

int main(int argc, char **argv) {
    if (argc!=5) return 1;
    check_gaits((links_mm){atof(argv[1]),atof(argv[2]),atof(argv[3])},atof(argv[4]));
    check_pulses();
    const uint32_t all = (1u << CHANNELS) - 1u;
    assert(a1_grant_starts(all,0,3300,5000,0,true)==1);
    assert(a1_grant_starts(all,0,3700,5000,0,true)==1);
    assert(a1_grant_starts(4,3,3700,5000,0,true)==0);
    assert(a1_grant_starts(4,1,3700,5000,0,true)==0);
    assert(a1_grant_starts(all,0,3700,2687,0,true)==0);
    assert(a1_grant_starts(all,0,3700,2688,0,true)==1);
    assert(a1_grant_starts(4,0,3700,5000,0,true)==4);
    assert(a1_grant_starts(1u<<21,0,4200,5000,0,true)==(1u<<21));
    assert(!a1_grant_starts(1,1,3700,5000,0,true));
    assert(!a1_grant_starts(all,0,3299,5000,0,true));
    assert(!a1_grant_starts(all,0,3700,5000,0,false));
    assert(!a1_grant_starts(all+1,0,3700,5000,0,true));
    puts("A1 staggered start admission, active load and 25% margin OK");
    // A streaming head leaves room for a start only near a full battery.
    assert(!a1_grant_starts(all,0,3816,5000,HEAD_STREAMING_MA,true));
    assert(a1_grant_starts(all,0,3817,5000,HEAD_STREAMING_MA,true)==1);
    assert(!a1_grant_starts(all,0,4200,5000,~0u,true));
    assert(pace_percent(3299)==0 && pace_percent(3300)==50 && pace_percent(3500)==75);
    assert(pace_percent(3700)==100 && pace_percent(4200)==100);
    puts("Head load in start admission and low-battery pace OK");
    watchdog wd={false,0};
    assert(!lease_tick(&wd,0,100,true));
    wd=(watchdog){true,UINT32_MAX-40};
    assert(lease_tick(&wd,20,100,true));
    assert(lease_tick(&wd,119,100,false));
    assert(!lease_tick(&wd,120,100,true));
    assert(!lease_tick(&wd,121,100,true));
    puts("100 ms lease, wraparound and latching OK");
    return 0;
}
