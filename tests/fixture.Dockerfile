FROM alpine:3.22
RUN head -c 1048576 /dev/urandom > /deleted-file
RUN mkdir /deleted-dir \
 && head -c 2097152 /dev/urandom > /deleted-dir/a \
 && head -c 3145728 /dev/urandom > /deleted-dir/b
RUN head -c 1048576 /dev/urandom > /overwritten
RUN head -c 2097152 /dev/urandom > /overwritten
RUN mkdir /recreated && head -c 4194304 /dev/urandom > /recreated/old
RUN head -c 1048576 /dev/urandom > /same-layer && rm /same-layer
RUN rm -rf /deleted-file /deleted-dir /overwritten /recreated \
 && mkdir /recreated
