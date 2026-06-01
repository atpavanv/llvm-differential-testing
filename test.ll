
define i32 @main() {

entry:

    %x=add i32 81,50

    %y=add i32 84,50

    %cmp=icmp sgt i32 %x,%y

    br i1 %cmp,label %true,label %false


true:

    %t=add i32 %x,%y

    ret i32 %t


false:

    %f=sub i32 %x,%y

    ret i32 %f

}
