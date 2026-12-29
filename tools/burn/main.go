// Binary reference adapter for the manual Python burn runner.
package main

import (
	"bufio"
	"encoding/binary"
	"io"
	"os"

	"github.com/segmentio/ksuid"
)

func must(err error) {
	if err != nil {
		panic(err)
	}
}

func main() {
	in := bufio.NewReader(os.Stdin)
	out := bufio.NewWriter(os.Stdout)
	switch os.Args[1] {
	case "encode":
		var raw [20]byte
		for {
			if _, err := io.ReadFull(in, raw[:]); err == io.EOF {
				break
			} else {
				must(err)
			}
			id, err := ksuid.FromBytes(raw[:])
			must(err)
			out.WriteString(id.String())
		}
	case "decode":
		var text [27]byte
		for {
			if _, err := io.ReadFull(in, text[:]); err == io.EOF {
				break
			} else {
				must(err)
			}
			id, err := ksuid.Parse(string(text[:]))
			// Each response has a status byte, 20 raw bytes and a Unix timestamp.
			var record [29]byte
			if err == nil {
				rebuilt, err := ksuid.FromParts(id.Time(), id.Payload())
				must(err)
				if rebuilt != id {
					panic("Go FromParts mismatch")
				}
				record[0] = 1
				copy(record[1:21], id[:])
				binary.BigEndian.PutUint64(record[21:], uint64(id.Time().Unix()))
			}
			out.Write(record[:])
		}
	case "generate":
		for i := 0; i < 100_000; i++ {
			id, err := ksuid.NewRandom()
			must(err)
			out.Write(id[:])
			out.WriteString(id.String())
		}
	default:
		panic("expected encode, decode or generate")
	}
	must(out.Flush())
}
