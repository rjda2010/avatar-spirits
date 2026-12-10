// Windows entry point for the batch launcher, with the game folder as its working directory.
package main

import (
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
)

func main() {
	path, err := os.Executable()
	if err == nil {
		command := exec.Command("cmd.exe", "/d", "/c", "Launch Spirits.bat")
		command.Dir = filepath.Dir(path)
		command.Stdin, command.Stdout, command.Stderr = os.Stdin, os.Stdout, os.Stderr
		err = command.Run()
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
