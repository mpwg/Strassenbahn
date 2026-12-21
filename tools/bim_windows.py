# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fenster mit tiefen Laibungen und angedeuteten Innenräumen unter der Glastönung."""

from bim_mesh import BLACK, CHROME, RUBBER, STEEL, WINDOW, Y, Z, add, mul


def silhouette(m, p, horizontal, up, size, variant, driver=False):
    """Sitzender Fahrgast im Schatten. Die Reflexion folgt derselben Scheibenebene."""
    def shape(points, color, depth):
        m.fan([p(u*size,v*size,depth) for u,v in points], WINDOW|color)
    def oval(u,v,w,h,color,depth):
        m.rect(p(u*size,v*size,depth),horizontal,up,w*size,h*size,WINDOW|color,min(w,h)*size*.38)

    coat = (0x385361,0x42343B,0x18272A,0x554340,0x2F4456)[variant%5]
    skin = (0x936E58,0x705D50,0x886E58,0xA38266)[variant%4]
    hair = (0x292625,0x4F4639,0x16242B,0x655A4A)[variant%4]
    if driver:
        coat=0x465F75
    # Vom unteren Fensterrand aus gesehen, Kopf je nach Sitzreihe unterschiedlich hoch.
    shape([(-.226,0),(.214,0),(.194,.201),(.154,.252),(.057,.282),(-.11,.27),(-.184,.225)],coat,0)
    oval(0,.301,.109,.12,skin,.002)
    oval(.002,.412,.194,.233,skin,.004)
    if driver:
        shape([(-.102,.428),(-.107,.488),(-.055,.543),(.026,.556),(.099,.515),(.091,.452),(.045,.488),(-.057,.469)],hair,.006)
        for side in (-1,1):
            oval(.041*side,.426,.053,.013,0x4E4743,.008)
            shape([(side*.01,.20),(side*.106,.258),(side*.073,.293)],0x80919A,.005)
        oval(0,.35,.053,.012,0x775849,.008)
    else:
        d=1 if variant%2 else -1
        length=.364 if variant%3 else .25
        shape([(d*.015,length),(d*.101,length),(d*.113,.452),(d*.067,.537),(-d*.052,.54),
               (-d*.097,.499),(d*.017,.439)],hair,.007)


def inset(m,t,s,c,h,cy,span,idx,cab):
    """Die Wagenwand endet am Fensterrahmen. Die Rückwand liegt 18 Zentimeter dahinter."""
    x = s*t.width
    axis = mul(Z,-s)
    def pos(dx,dy,depth):
        return (x+s*depth,cy+dy,c-s*dx)
    def rect(dx,dy,d,w,height,color,r=0.):
        m.rect(pos(dx,dy,d),axis,Y,w,height,color,r)

    width = span-(.082 if t.old else .043)
    hw, hh=width/2,h/2
    border=t.top if t.old else BLACK
    # Leibung aus vier umlaufenden Profilen. Die äußere Dichtung sitzt auf dem Blech.
    for sign in (-1,1):
        m.rect(pos(sign*(span+width)/4,0,0),axis,Y,(span-width)/2,h,border)
        m.rect(pos(sign*hw,0,-.077), (s,0,0),Y,.214,h,RUBBER)
        m.rect(pos(0,sign*hh,-.077),axis,(s,0,0),width,.214,RUBBER)
        rect(sign*(hw-.019),0,.017,.041,h,0x11151A)
        rect(0,sign*(hh-.017),.017,width,.034,0x151A21)
        rect(sign*(hw-.037),0,.003,.012,h-.064,STEEL if t.old else 0x475159)
        for sy in (-1,1):
            m.tri(pos(sign*(hw-.037),sy*(hh-.036),.016),pos(sign*(hw-.089),sy*(hh-.036),.016),
                  pos(sign*(hw-.037),sy*(hh-.093),.016),RUBBER)
    # Der dunkle Streifen der Gepäckverkleidung oberhalb der gegenüberliegenden Fenster.
    rect(0,0,-.18,width,h,WINDOW|(0x2B3F47 if t.old else 0x172933))
    rect(0,.021,-.171,width-.087,h*.57,WINDOW|(0x55727A if t.old else 0x3C545A),.049)
    rect(.06*width,.021,-.168,.069,h*.575,WINDOW|0x202C34)
    rect(0,hh-.11,-.16,width*.78,.023,WINDOW|0x8B9894)
    rect(0,hh-.14,-.132,width,.022,WINDOW|0x536064)
    # Das Wageninnere liegt hinter der äußeren Dichtung, damit beim Schwenken Parallaxe entsteht.
    if not cab and span>.58:
        seed = (idx*19+round(c*29)+s*7)%29
        y=-hh+.038
        rail=WINDOW|(0x778783 if t.old else 0xB5904C)
        rect(-.354*width,0,-.08,.022,h-.063,rail)
        rect(0,hh-.136,-.087,width,.017,rail)
        rect(width*.018,y+.035,-.095,width*.89,.066,WINDOW|0x26373C)
        for col in range(2 if span>1.17 else 1):
            dx = width*((.226 if col else -.147) if span>1.17 else .022)
            occupancy=seed+col*13
            if occupancy%4 in (0,1):
                def seat(a,b,d,pos=pos,dx=dx,y=y):
                    return pos(dx+a,y+b,-.113+d)
                silhouette(m,seat,axis,Y,(.695 if t.old else 1.01)+.047*(occupancy%3),occupancy)
            rect(dx,y+.096,-.066,min(.393,width*.36),.194,WINDOW|0x1C3442,.042)
            rect(dx,y+.181,-.061,min(.312,width*.32),.025,WINDOW|0x55666B)
        rect(.004,y+.1,-.027,width-.08,.018,WINDOW|0x63747C)
        # Teilgeöffnete Klappfenster am E2 und ULF.
        if t.old or (t.ulf and idx%2==0):
            rect(0,hh-.132,-.016,width-.078,.19,WINDOW|0x273940)
            rect(0,hh-.225,.011,width-.029,.027,CHROME if t.old else RUBBER)
            rect(0,hh-.194,.017,min(.147,width*.52),.023,RUBBER)
            if t.old and seed%3==0:
                m.quad(pos(-hw+.04,hh-.036,-.02),pos(hw-.04,hh-.036,-.02),pos(hw-.04,hh-.205,.034),
                       pos(-hw+.04,hh-.205,.034),WINDOW|0x1B2529)
                rect(0,hh-.211,.037,width-.067,.011,STEEL)
    # Kleine Warnaufkleber und die schwarze Scheibenkante unten.
    rect(0,-hh+.038,.013,width-.031,.016,WINDOW|0x213036)
    if not t.old and idx%3==0 and span>.75:
        rect(hw-.13,-hh+.106,.016,.112,.069,0xCAD1CA)
        rect(hw-.13,-hh+.091,.019,.106,.017,0xB53228)


def driver_window(m,t,face,direction,up,lower,upper,half,lead):
    """Drei gestaffelte Ebenen für den Führerstand hinter der Frontscheibe."""
    mid=(lower+upper)/2
    def panel(x,y,d,w,h,color,r=0.):
        m.rect(face(x,y,d),direction,up,w,h,WINDOW|color,r)
    panel(0,mid,.014,2*half-.067,upper-lower-.087,0x162732,.106 if t.old else .042)
    for sign in (-1,1):
        panel(sign*.435,mid-.022,.017,.413,upper-lower-.273,0x405866,.025)
        panel(sign*.435,mid+.103,.019,.417,.027,0x213743)
        panel(sign*.235,mid-.011,.021,.047,upper-lower-.273,0x293337)
        panel(sign*(half-.121),mid,.02,.025,upper-lower-.159,0x152531)
    if lead:
        panel(-.121,mid-.146,.022,.408,.583,0x1B2A31,.075)
        panel(0,upper-(.136 if t.old else .485),.019,1.161,.094,0x2F3B44,.013)
        def seat(a,b,d):
            return face(-.101-a, t.eye[1]-.421+b,.025+d)
        silhouette(m,seat,direction,up,1.,2,True)
        panel(0,lower+.118,.038,2*half-.152,.139,0x14222C,.031)
        panel(0,lower+.194,.039,1.263,.024,0x47555A)
        panel(.427,lower+.233,.04,.247,.086,0x1D2831,.009)
        # Abgeschattete Scheibenränder oberhalb des Fahrpults.
        panel(0,lower+.069,.041,1.209,.027,0x36464B)
    else:
        panel(0,mid-.164,.024,1.122,.034,0x957C44)
        panel(-.316,mid,.025,.025,upper-lower-.14,0x957C44)
