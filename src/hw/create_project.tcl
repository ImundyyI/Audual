# hw/create_project.tcl
set hw_dir   [file dirname [file normalize [info script]]]
set proj_dir [file join $hw_dir build vivado]

catch {close_project -quiet}

proc find_files {dir pattern} {
    set found [glob -nocomplain -directory $dir -types f $pattern]
    foreach sub [glob -nocomplain -directory $dir -types d *] {
        set found [concat $found [find_files $sub $pattern]]
    }
    return $found
}

create_project audual $proj_dir -part xc7z020clg400-1 -force
set_property board_part tul.com.tw:pynq-z2:part0:1.0 [current_project]
set_property target_language Verilog [current_project]

# IP repositories (must be registered before any IP import / BD source)
set digilent_repo [file join $hw_dir libraries digilent_ip]
if {![file isdirectory $digilent_repo]} {
    puts "WARNING: Digilent IP repo not found at $digilent_repo (run: git submodule update --init)"
}
set_property ip_repo_paths [list $digilent_repo] [current_project]
update_ip_catalog -rebuild

# Sanity check: confirm the Digilent IPs were picked up
set rgb2dvi_defs [get_ipdefs -quiet *rgb2dvi*]
if {[llength $rgb2dvi_defs] == 0} {
    puts "WARNING: rgb2dvi not found in IP catalog. Check $digilent_repo"
} else {
    puts "Found Digilent IP: $rgb2dvi_defs"
}

# Design sources (Verilog + SystemVerilog)
set mod_dir [file join $hw_dir modules]
set src_files [concat [find_files $mod_dir *.v] [find_files $mod_dir *.sv]]
if {[llength $src_files] > 0} { add_files $src_files }

# Vivado detects .v as Verilog automatically; .sv needs to be marked explicitly
set sv_files [get_files -quiet -filter {NAME =~ *.sv}]
if {[llength $sv_files] > 0} { set_property file_type {SystemVerilog} $sv_files }

add_files -fileset constrs_1 [find_files [file join $hw_dir constraints] *.xdc]

# Testbenches
set tb_dir [file join $hw_dir tests vivado_tb]
set vtb [concat [find_files $tb_dir *.v] [find_files $tb_dir *.sv]]
if {[llength $vtb] > 0} {
    add_files -fileset sim_1 $vtb
    set sv_tb [get_files -quiet -of_objects [get_filesets sim_1] -filter {NAME =~ *.sv}]
    if {[llength $sv_tb] > 0} { set_property file_type {SystemVerilog} $sv_tb }
}

# import IP. from hw/ip/ directory.
set ip_src [file join $hw_dir ip]
set xci_files [find_files $ip_src *.xci]
puts "IP search dir : $ip_src"
puts "XCI found     : $xci_files"

if {[llength $xci_files] > 0} {
    foreach xci $xci_files {
        import_ip $xci
    }
    catch {upgrade_ip -quiet [get_ips]}
    generate_target all [get_ips]
    foreach ip [get_ips] {
        catch {create_ip_run [get_files -quiet "[get_property NAME $ip].xci"]}
    }
} else {
    puts "WARNING: no .xci files under $ip_src"
}

# Block design (skipped until bd.tcl has been exported)
set bd_script [file join $hw_dir bd bd.tcl]
if {[file exists $bd_script] && [file size $bd_script] > 0} {
    source $bd_script
    set bd_file [get_files *.bd]
    generate_target all $bd_file
    make_wrapper -files $bd_file -top -import -fileset sources_1
    set_property top [file rootname [file tail $bd_file]]_wrapper [current_fileset]
} else {
    puts "No block design script yet, skipping."
}
update_compile_order -fileset sources_1